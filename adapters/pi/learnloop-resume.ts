// pi extension: inject the learnloop briefing at session start and after compaction.
//
// It runs ../learnloop-resume-hook.sh for the session's cwd and adds the output to the
// conversation as a custom message. Outside a teaching workspace the script prints
// nothing, and so this extension does nothing. It needs no npm packages.
import { realpathSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const here = (() => {
	try {
		return dirname(realpathSync(fileURLToPath(import.meta.url)));
	} catch {
		return dirname(realpathSync(__filename));
	}
})();
const HOOK = process.env.LEARNLOOP_RESUME_HOOK || join(here, "..", "learnloop-resume-hook.sh");
const TYPE = "learnloop-briefing";

export default function (pi: ExtensionAPI) {
	// Set when a briefing could not be sent right away. The next prompt carries it.
	let pending = false;

	async function briefing(cwd: string): Promise<string> {
		try {
			const r = await pi.exec("sh", [HOOK, cwd], { timeout: 15000 });
			return r.code === 0 ? r.stdout.trim() : "";
		} catch {
			return "";
		}
	}

	async function inject(cwd: string): Promise<void> {
		const text = await briefing(cwd);
		if (!text) return;
		try {
			// No triggerTurn: this adds context but does not start a model call.
			pi.sendMessage({ customType: TYPE, content: text, display: false });
		} catch {
			pending = true;
		}
	}

	pi.on("session_start", async (event, ctx) => {
		if (event.reason === "reload") return; // history is unchanged, the briefing is already in it
		await inject(ctx.cwd);
	});

	pi.on("session_compact", async (event, ctx) => {
		// After overflow recovery pi retries the interrupted turn itself. Adding a message
		// in the middle of that retry could confuse it, so wait for the next prompt.
		if (event.willRetry) {
			pending = true;
			return;
		}
		await inject(ctx.cwd);
	});

	pi.on("before_agent_start", async (_event, ctx) => {
		if (!pending) return;
		pending = false;
		const text = await briefing(ctx.cwd);
		if (!text) return;
		return { message: { customType: TYPE, content: text, display: false } };
	});
}
