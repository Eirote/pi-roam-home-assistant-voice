import {
	checkValue,
	contribute,
	defineFacet,
	obj,
	SessionId,
	type Static,
	str,
	withCancel,
} from "@earendil-works/pi-roam/v1";
import {
	ConfigFiles,
	configFile,
	defineConfigFile,
	Http,
	type HttpRequest,
	type HttpResponse,
	matchesHash,
	ServerRuntime,
} from "@earendil-works/pi-roam/v1/server";
import { Assistant, Turn } from "./contract.ts";
import { voice } from "./plugin.ts";

const Config = defineConfigFile({
	name: "eirote.voice.json",
	format: "json",
	schema: obj({ session: SessionId, tokenHash: str({ min: 64, max: 64 }) }),
	display: { "/session": "present", "/tokenHash": "present" },
	reporters: [],
});
function json(status: number, value: Record<string, string | number>): HttpResponse {
	return { kind: "json", status, value, headers: { "Cache-Control": "no-store" } };
}
export default defineFacet((host, facet) => {
	facet.contribute(ConfigFiles, [Config]);
	contribute(host, voice.id("routes"), (self) => {
		const settings = self.follow(configFile(self, Config).attach);
		const runtime = self.registry(ServerRuntime);
		function authenticate(req: HttpRequest) {
			const layer = settings.value.layers.pi;
			const token = /^Bearer ([A-Za-z0-9_-]{43})$/.exec(req.headers.get("authorization") ?? "")?.[1];
			if (layer.kind !== "read" || !token || !matchesHash(token, layer.value.tokenHash)) return undefined;
			return layer.value.session;
		}
		let busy = false;
		self.contribute(Http, {
			routes: {
				"GET /api/voice/v1/health": {
					public: true,
					handler: async (req) =>
						authenticate(req) ? json(200, { version: 1 }) : json(401, { error: "unauthorized" }),
				},
				"POST /api/voice/v1/conversation": {
					public: true,
					handler: async (req, ctx) => {
						const session = authenticate(req);
						if (!session) return json(401, { error: "unauthorized" });
						const body = await req.json(24576);
						if (checkValue(Turn, body) !== undefined) return json(400, { error: "invalid_turn" });
						const turn = body as Static<typeof Turn>;
						if (!turn.text.trim() || !/^[a-zA-Z0-9_-]+$/.test(turn.requestId))
							return json(400, { error: "invalid_turn" });
						if (session !== authenticate(req)) return json(401, { error: "unauthorized" });
						if (busy) return json(409, { error: "busy" });
						busy = true;
						const { context, cancel } = withCancel(ctx);
						let expired = false;
						const timer = setTimeout(() => {
							expired = true;
							cancel();
						}, 60000);
						try {
							const result = await runtime.value.host.root(
								async (root) => (await root.get(Assistant, { session })).ask(turn, root),
								context,
							);
							if (session !== authenticate(req)) return json(401, { error: "unauthorized" });
							return json(200, { requestId: turn.requestId, speech: result.speech });
						} catch {
							return expired ? json(504, { error: "timeout" }) : json(502, { error: "assistant_unavailable" });
						} finally {
							clearTimeout(timer);
							cancel();
							busy = false;
						}
					},
				},
			},
		});
	});
});
