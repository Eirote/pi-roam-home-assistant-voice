import { AssistantEntry, allow, constant, defineFacet, deny, until } from "@earendil-works/pi-roam/v1";
import { SessionHarness } from "@earendil-works/pi-roam/v1/worker/harness";
import { Assistant } from "./contract.ts";
import { voice } from "./plugin.ts";

export default defineFacet((host) => {
	host.serve(
		Assistant,
		(_params, _principal, _admitted, self) => {
			const harness = self.registry(SessionHarness);
			return {
				ask: async ({ requestId, text }, ctx) => {
					const open = await until(harness, (value) => value !== undefined, ctx);
					if (!open || open.closing) throw new Error("Voice session unavailable");
					const id = await open.submit(
						undefined,
						{
							text,
							requestId: `${voice.name}:${requestId}`,
							whenBusy: "followUp",
							author: { kind: "plugin", plugin: voice.name, name: "Home Assistant Voice" },
						},
						ctx,
					);
					// A timeout only detaches the waiter. The same request ID can recover the result.
					const submission = await open.durable.submission(id, ctx);
					const result = await submission?.wait(ctx);
					if (result?.status !== "done" || result.type !== "input") throw new Error("No answer");
					const found = await open.durable.commit((tx) => tx.entry(result.answer), ctx);
					const message = found && AssistantEntry.is(found) ? found.model?.[0] : undefined;
					if (message?.role !== "assistant" || message.stopReason !== "stop") throw new Error("Incomplete answer");
					const speech = message.content
						.flatMap((part) => (part.type === "text" ? [part.text] : []))
						.join("")
						.trim();
					if (!speech) throw new Error("Empty answer");
					return { speech };
				},
			};
		},
		{ admit: (_params, principal) => constant(principal.kind === "server" ? allow({}) : deny("Server only")) },
	);
});
