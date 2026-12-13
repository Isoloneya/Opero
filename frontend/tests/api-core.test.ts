import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { describeError, request, requestAllPages } from "@/lib/api-core";

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("describeError", () => {
  it("returns a string detail as is", () => {
    expect(describeError("Недостатньо прав", "fallback")).toBe("Недостатньо прав");
  });

  it("joins FastAPI validation messages instead of showing [object Object]", () => {
    const detail = [{ loc: ["body", "quantity"], msg: "Input should be greater than 0" }, { msg: "Field required" }];
    expect(describeError(detail, "fallback")).toBe("Input should be greater than 0; Field required");
  });

  it("falls back for missing or unknown details", () => {
    expect(describeError(undefined, "fallback")).toBe("fallback");
    expect(describeError([], "fallback")).toBe("fallback");
    expect(describeError({ nope: true }, "fallback")).toBe("fallback");
  });
});

describe("request", () => {
  beforeEach(() => {
    localStorage.setItem("opero_access_token", "stale-token");
  });

  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("shows a readable message for validation errors", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: [{ msg: "Input should be greater than 0" }] }, 422));
    await expect(request("/requests", { method: "POST", token: "t", body: {} }, "fallback")).rejects.toThrow(
      "Input should be greater than 0",
    );
  });

  it("uses the fallback message when the server answers with non-JSON", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<html>Bad gateway</html>", { status: 502 }));
    await expect(request("/tasks", { token: "t" }, "Не вдалося отримати список задач")).rejects.toThrow(
      "Не вдалося отримати список задач",
    );
  });

  it("reports a network failure clearly", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(request("/tasks", { token: "t" }, "fallback")).rejects.toThrow("Не вдалося з'єднатися із сервером");
  });

  it("clears the token and sends the user to /login when the session has expired", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: "Недійсний токен" }, 401));
    const assign = vi.fn();
    vi.stubGlobal("location", { pathname: "/dashboard", assign });

    await expect(request("/auth/me", { token: "stale-token" }, "fallback")).rejects.toThrow("Недійсний токен");

    expect(localStorage.getItem("opero_access_token")).toBeNull();
    expect(assign).toHaveBeenCalledWith("/login");
    vi.unstubAllGlobals();
  });

  it("does not redirect for a failed login (no token involved)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: "Невірний email або пароль" }, 401));
    const assign = vi.fn();
    vi.stubGlobal("location", { pathname: "/login", assign });

    await expect(request("/auth/login", { method: "POST", body: {} }, "fallback")).rejects.toThrow("Невірний email або пароль");

    expect(assign).not.toHaveBeenCalled();
    expect(localStorage.getItem("opero_access_token")).toBe("stale-token");
    vi.unstubAllGlobals();
  });

  it("returns undefined for 204 responses", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));
    await expect(request("/users/1", { method: "DELETE", token: "t" }, "fallback")).resolves.toBeUndefined();
  });
});

describe("requestAllPages", () => {
  afterEach(() => vi.restoreAllMocks());

  it("loads every page so dropdowns are not silently truncated", async () => {
    const all = Array.from({ length: 230 }, (_, index) => ({ id: index + 1 }));
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = new URL(String(input), "http://localhost");
      const page = Number(url.searchParams.get("page"));
      const size = Number(url.searchParams.get("page_size"));
      return json({ items: all.slice((page - 1) * size, page * size), total: all.length, page, page_size: size });
    });

    const result = await requestAllPages<{ id: number }>("/products", "t", "fallback");

    expect(result.items).toHaveLength(230);
    expect(result.items.at(-1)?.id).toBe(230);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });
});
