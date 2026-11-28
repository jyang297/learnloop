// opencode plugin: restore the learnloop briefing at session start and after compaction.
//
// - experimental.chat.system.transform adds the briefing to the system prompt. opencode
//   rebuilds the system prompt on every model step, so this covers session start and the
//   steps after a compaction. The briefing is computed once per session and again after
//   each compaction, so the system prompt stays stable between those points.
// - experimental.session.compacting also gives the fresh briefing to the model that writes
//   the compaction summary.
// - event "session.compacted" throws the cached briefing away.
//
// The briefing comes from ../learnloop-resume-hook.sh, which prints nothing outside a
// teaching workspace. No npm packages are needed. This file must export only the plugin
// function, because opencode rejects any other export.
import { execFile } from "node:child_process";
import { realpathSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "@opencode-ai/plugin";

const here = dirname(realpathSync(fileURLToPath(import.meta.url)));
const HOOK = process.env.LEARNLOOP_RESUME_HOOK || join(here, "..", "learnloop-resume-hook.sh");

function run(cwd: string): Promise<string> {
	return new Promise((resolve) => {
		try {
			execFile("sh", [HOOK, cwd], { timeout: 15000, encoding: "utf8" }, (err, stdout) => {
				resolve(err ? "" : String(stdout).trim());
			});
		} catch {
			resolve("");
		}
	});
}

export const LearnloopResume: Plugin = async ({ directory }) => {
	const cache = new Map<string, string>();

	return {
		"experimental.chat.system.transform": async (input, output) => {
			// Calls without a session (for example title generation) get nothing.
			const id = input.sessionID;
			if (!id) return;
			let text = cache.get(id);
			if (text === undefined) {
				text = await run(directory);
				if (text) cache.set(id, text); // outside a workspace nothing is cached, and the next call re-checks
			}
			if (text) output.system.push(text);
		},

		"experimental.session.compacting": async (_input, output) => {
			const text = await run(directory);
			if (!text) return;
			output.context.push(
				[
					"The learnloop briefing below was restored from the workspace files. It is re-injected into the system prompt after this compaction, so do not copy it into the summary.",
					"Do keep anything it cannot contain: what the learner said or attempted in the last few messages, and what you were about to do.",
					"",
					text,
				].join("\n"),
			);
		},

		event: async ({ event }) => {
			const e = event as { type: string; properties?: { sessionID?: string } };
			if (e.type === "session.compacted" && e.properties?.sessionID) {
				cache.delete(e.properties.sessionID);
			}
		},
	};
};
