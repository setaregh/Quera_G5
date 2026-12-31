import assert from "node:assert/strict";
const api = "http://127.0.0.1:8000/api/v1/";
async function check(username, role) {
  const login = await fetch(api + "auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password: "lost-items-demo" }),
  });
  assert.equal(login.status, 200, username + " login");
  const { access_token } = await login.json();
  const headers = { Authorization: "Bearer " + access_token };
  try {
    const me = await fetch(api + "auth/me", { headers });
    assert.equal(me.status, 200);
    const user = await me.json();
    assert.equal(user.username, username);
    assert.equal(user.role, role);
    const trips = await fetch(api + "trips", { headers });
    if (role === "operator") assert.equal(trips.status, 403);
    else {
      assert.equal(trips.status, 200);
      const rows = await trips.json();
      assert.ok(rows.length >= 2);
      for (const row of rows)
        for (const key of [
          "id",
          "origin",
          "destination",
          "started_at",
          "ended_at",
        ])
          assert.ok(row[key]);
    }
  } finally {
    const logout = await fetch(api + "auth/logout", {
      method: "POST",
      headers,
    });
    assert.equal(logout.status, 204);
  }
  assert.equal((await fetch(api + "auth/me", { headers })).status, 401);
  console.log(username + " passed");
}
for (const role of ["passenger", "operator"])
  for (const n of [1, 2]) await check(role + n, role);
