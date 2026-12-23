import { method, obj, Session, SessionId, str } from "@earendil-works/pi-roam/v1";
import { voice } from "./plugin.ts";
export const Turn = obj({ requestId: str({ min: 1, max: 100 }), text: str({ min: 1, max: 4096 }) });
export const Assistant = voice.remote("assistant", {
	version: 1,
	params: { session: SessionId },
	hostAddress: ({ session }) => Session({ session }),
	admission: obj({}),
	methods: { ask: method(Turn, obj({ speech: str() })) },
});
