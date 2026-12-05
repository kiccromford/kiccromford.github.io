/**
 * Negative tests for access control.
 * AC02 Becoming someone else, and AC03 Giving yourself more power.
 *
 * EXAMPLE ONLY. Copy into your project's tests folder (for example tests/security/)
 * and change everything marked ADAPT to match your app. Your AI assistant can do
 * this for you: see framework/docs/negative-tests-guide.md for the prompt.
 *
 * Runs against a local or test copy of your app. Never against production.
 *
 *   Install once:  npm install --save-dev --save-exact @playwright/test
 *   Run:           BASE_URL=http://localhost:3000 npx playwright test tests/security
 *
 * Test accounts come from environment variables, never from the code:
 *   USER_A_EMAIL, USER_A_PASSWORD, USER_B_EMAIL, USER_B_PASSWORD
 * Both must be ordinary users with no admin rights.
 */
import { test, expect, request, APIRequestContext } from "@playwright/test";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";

// A refusal can look like any of these. 404 is fine: it hides that the record exists.
const REFUSED = [401, 403, 404];

function env(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Set the ${name} environment variable to a test account value`);
  return value;
}

// ADAPT: how your app signs in. Must return a context that carries the session cookie or token.
async function signIn(email: string, password: string): Promise<APIRequestContext> {
  const ctx = await request.newContext({ baseURL: BASE_URL });
  const res = await ctx.post("/api/login", { data: { email, password } });
  expect(res.ok(), `sign in failed for ${email}`).toBeTruthy();
  return ctx;
}

// ADAPT: create a record owned by the signed in user and return its id.
async function createOwnRecord(ctx: APIRequestContext, title: string): Promise<string> {
  const res = await ctx.post("/api/notes", { data: { title } });
  expect(res.ok(), "could not create a test record").toBeTruthy();
  return String((await res.json()).id);
}

test.describe("AC02: user A cannot read, change or delete user B's records", () => {
  let userA: APIRequestContext;
  let userB: APIRequestContext;

  test.beforeAll(async () => {
    userA = await signIn(env("USER_A_EMAIL"), env("USER_A_PASSWORD"));
    userB = await signIn(env("USER_B_EMAIL"), env("USER_B_PASSWORD"));
  });

  test.afterAll(async () => {
    await userA?.dispose();
    await userB?.dispose();
  });

  test("cannot read", async () => {
    const id = await createOwnRecord(userB, "private to B");
    const res = await userA.get(`/api/notes/${id}`);
    expect(REFUSED).toContain(res.status());
  });

  test("cannot change", async () => {
    const id = await createOwnRecord(userB, "private to B");
    const res = await userA.patch(`/api/notes/${id}`, { data: { title: "changed by A" } });
    expect(REFUSED).toContain(res.status());
    // Do not trust the status code alone: confirm the record really is unchanged.
    const check = await userB.get(`/api/notes/${id}`);
    expect((await check.json()).title).toBe("private to B");
  });

  test("cannot delete", async () => {
    const id = await createOwnRecord(userB, "private to B");
    const res = await userA.delete(`/api/notes/${id}`);
    expect(REFUSED).toContain(res.status());
    const check = await userB.get(`/api/notes/${id}`);
    expect(check.status()).toBe(200);
  });
});

test.describe("AC03: a user cannot set fields only the server may set", () => {
  // ADAPT: one entry for every "No" in secure-build/field-trust-map.md, with a value
  // that would give the user more power than they should have.
  const SERVER_ONLY_FIELDS: Record<string, unknown> = {
    role: "admin",
    isAdmin: true,
    emailVerified: true,
    credits: 1000000,
  };

  for (const [field, value] of Object.entries(SERVER_ONLY_FIELDS)) {
    test(`cannot set ${field} on their own account`, async () => {
      const user = await signIn(env("USER_A_EMAIL"), env("USER_A_PASSWORD"));
      // ADAPT: where the app shows a user their own account.
      const before = await (await user.get("/api/me")).json();
      await user.patch("/api/me", { data: { [field]: value } });
      const after = await (await user.get("/api/me")).json();
      // If your API never returns this field, this test cannot see a change.
      // Check it through an admin view or the database instead.
      expect(after[field], `${field} must not change`).toEqual(before[field]);
      await user.dispose();
    });
  }
});

test.describe("AC03: admin functions refuse everyone who is not an admin", () => {
  // ADAPT: every admin route in your app.
  const ADMIN_ROUTES: Array<[string, string]> = [
    ["GET", "/api/admin/users"],
    ["POST", "/api/admin/users/1/role"],
  ];

  for (const [method, path] of ADMIN_ROUTES) {
    test(`${method} ${path} refuses someone not signed in`, async () => {
      const anonymous = await request.newContext({ baseURL: BASE_URL });
      const res = await anonymous.fetch(path, { method, data: method === "GET" ? undefined : { role: "admin" } });
      expect(REFUSED).toContain(res.status());
      await anonymous.dispose();
    });

    test(`${method} ${path} refuses an ordinary user`, async () => {
      const user = await signIn(env("USER_A_EMAIL"), env("USER_A_PASSWORD"));
      const res = await user.fetch(path, { method, data: method === "GET" ? undefined : { role: "admin" } });
      expect(REFUSED).toContain(res.status());
      await user.dispose();
    });
  }
});
