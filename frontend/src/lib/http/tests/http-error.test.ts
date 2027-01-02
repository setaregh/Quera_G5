import { AxiosError } from "axios";
import { afterEach, expect, it, vi } from "vitest";
import { get, post } from "@/lib/http/client";
import {
  errorText,
  isRefused,
  isUnauthorized,
  toRequestError,
} from "@/lib/http/http-error";

afterEach(() => vi.unstubAllGlobals());

const failureOf = (answer: () => Promise<Response>) => {
  vi.stubGlobal("fetch", answer);
  return post("cases", "sample", {}).then(
    () => undefined,
    (error: unknown) => error,
  );
};

it.each([
  [409, { error: { code: "case_closed" } }, "پرونده بسته شده است."],
  [403, {}, "اجازهٔ انجام این کار را ندارید."],
  [418, null, "مشکلی پیش آمد. دوباره تلاش کنید."],
])("explains a refusal: %i", async (status, body, text) => {
  const error = await failureOf(async () => Response.json(body, { status }));
  expect(errorText(error)).toBe(text);
  expect(isRefused(error)).toBe(true);
});

it.each([
  [500, "مشکلی در سرور پیش آمد"],
  [502, "سرور در دسترس نیست"],
  [503, "سرور الان شلوغ است"],
  [504, "سرور دیر پاسخ داد"],
])("does not take a server failure for a refusal: %i", async (status, text) => {
  const error = await failureOf(
    async () => new Response("<html></html>", { status }),
  );
  expect(errorText(error)).toContain(text);
  expect(isRefused(error)).toBe(false);
});

it("keeps an answer that cannot be read uncertain", async () => {
  const error = await failureOf(async () => new Response("<html></html>"));
  expect(errorText(error)).toBe("مشکلی پیش آمد. دوباره تلاش کنید.");
  expect(isRefused(error)).toBe(false);
});

it("tells a lost connection, no internet and a slow server apart", async () => {
  const lost = async () => {
    throw new TypeError("Failed to fetch");
  };
  expect(errorText(await failureOf(lost))).toContain("ارتباط قطع شد");
  vi.stubGlobal("navigator", { onLine: false });
  expect(errorText(await failureOf(lost))).toContain("اینترنت وصل نیست");
  vi.stubGlobal("navigator", { onLine: true });
  const slow = new AxiosError("timeout", AxiosError.ETIMEDOUT);
  expect(errorText(toRequestError(slow))).toContain("سرور دیر پاسخ داد");
});

it("knows when the session has ended", async () => {
  const error = await failureOf(async () => Response.json({}, { status: 401 }));
  expect(isUnauthorized(error)).toBe(true);
  expect(isRefused(error)).toBe(false);
});

it("leaves empty filters out of the address", async () => {
  const fetch = vi.fn(async (_path: string) => Response.json([]));
  vi.stubGlobal("fetch", fetch);
  await get("items", "sample", {
    limit: 20,
    status: undefined,
    vehicle: "پژو",
  });
  const asked = new URLSearchParams(fetch.mock.calls[0][0].split("?")[1]);
  expect([...asked]).toEqual([
    ["limit", "20"],
    ["vehicle", "پژو"],
  ]);
});
