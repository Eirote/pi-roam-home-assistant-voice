import assert from "node:assert/strict";
import { unlink, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import { BACKGROUND_CONTEXT as ctx, sessionOf } from "@earendil-works/pi-roam/v1";
import type { ModelId } from "@earendil-works/pi-roam/v1/providers";
import { hashToken, makeWorkspace, newToken, Things } from "@earendil-works/pi-roam/v1/server";
import { SessionControl, SessionWorkspace } from "@earendil-works/pi-roam/v1/sessions";
import { owner, TEST_MODEL_PROVIDER, testModelProvider, testServer } from "@earendil-works/pi-roam/v1/testing";

test("HTTP to isolated voice session", async (t) => {
	const plugins = [process.cwd()];
	const server = await testServer({ plugins: [...plugins, TEST_MODEL_PROVIDER] }, ctx);
	t.after(() => server.close(ctx));
	const by = await owner(server, ctx);
	const pi = await server.host.root(async (root) => (await root.get(Things, {})).pi({}, root), ctx);
	const provider = await testModelProvider(
		server,
		{ workspace: pi, by, script: ["20 Grad.", "Second answer.", "Third answer."] },
		ctx,
	);
	const { workspace } = await server.host.root(
		async (root) =>
			makeWorkspace(
				await root.get(Things, {}),
				SessionWorkspace,
				{
					workspace: pi,
					name: "Voice",
					input: { model: { provider, model: "faux-1" as ModelId, thinking: "off" }, location: null },
					by: { kind: "person", person: by.person },
				},
				root,
			),
		ctx,
	);
	const session = sessionOf(workspace);
	const url = `http://127.0.0.1:${server.port}/api/voice/v1/`;
	const token = newToken();
	const headers = { authorization: `Bearer ${token}`, "content-type": "application/json" };
	const health = () => fetch(`${url}health`, { headers });
	const post = (body: unknown) => fetch(`${url}conversation`, { method: "POST", headers, body: JSON.stringify(body) });
	assert.equal((await health()).status, 401);
	await writeFile(join(server.dataDir, "eirote.voice.json"), JSON.stringify({ session, tokenHash: hashToken(token) }));
	for (let i = 0; i < 100 && (await health()).status !== 200; i++) await delay(50);
	assert.equal((await health()).status, 200);
	assert.equal((await fetch(`${url}health`)).status, 401);
	const turn = { requestId: "test-1", text: "Wie warm ist es?" };
	assert.equal((await post({ ...turn, session })).status, 400);
	assert.equal((await post({ ...turn, text: " " })).status, 400);
	for (const body of [turn, turn, { ...turn, requestId: "test-2" }, turn]) {
		const response = await post(body);
		assert.deepEqual(await response.json(), {
			requestId: body.requestId,
			speech: body === turn ? "20 Grad." : "Second answer.",
		});
	}
	const history = await server.host.root(
		async (root) => (await root.get(SessionControl, { session })).answer({ entries: 40 }, root),
		ctx,
	);
	assert.deepEqual(
		history.answers.map((a) => a.text),
		["20 Grad.", "Second answer."],
	);
	for (const a of history.answers)
		assert.deepEqual(a.author, { kind: "plugin", plugin: "eirote.voice", name: "Home Assistant Voice" });
	await unlink(join(server.dataDir, "eirote.voice.json"));
	for (let i = 0; i < 100 && (await health()).status !== 401; i++) await delay(50);
	assert.equal((await post(turn)).status, 401);
	assert.deepEqual(server.errors, []);
});
