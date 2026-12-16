import type { ApiError } from "@/types/auth";

export const TOKEN_KEY = "opero_access_token";
export const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";

const LIST_PAGE_SIZE = 100;

type RequestOptions = {
  method?: string;
  token?: string;
  body?: unknown;
};

/** FastAPI повертає `detail` рядком, а для помилок валідації (422) — масивом об'єктів з полем `msg`. */
export function describeError(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (typeof item === "string" ? item : (item as { msg?: unknown })?.msg))
      .filter((message): message is string => typeof message === "string" && message.length > 0);

    if (messages.length > 0) {
      return messages.join("; ");
    }
  }

  return fallback;
}

/** Токен прострочений або недійсний: прибираємо його і повертаємо користувача на сторінку входу. */
function handleExpiredSession() {
  if (typeof window === "undefined") {
    return;
  }

  localStorage.removeItem(TOKEN_KEY);

  if (window.location.pathname !== "/login") {
    // Навмисна жорстка навігація: скидає стан застосунку після завершення сесії; роутера в цьому модулі немає.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign("/login");
  }
}

export async function request<T>(
  path: string,
  options: RequestOptions,
  errorMessage: string,
): Promise<T> {
  const headers: Record<string, string> = {};

  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`;
  }

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  let response: Response;

  try {
    response = await fetch(`${apiUrl}${path}`, {
      method: options.method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new Error("Не вдалося з'єднатися із сервером. Перевір підключення до мережі.");
  }

  if (!response.ok) {
    // Відповідь може бути не JSON (наприклад, 502/504 від платформи), тому парсимо обережно.
    const error = (await response.json().catch(() => null)) as ApiError | null;

    if (response.status === 401 && options.token) {
      handleExpiredSession();
    }

    throw new Error(describeError(error?.detail, errorMessage));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

type Paged<T> = { items: T[]; total: number; page: number; page_size: number };

/** Завантажує всі сторінки списку (для випадаючих списків і таблиць без пагінації). */
export async function requestAllPages<T>(
  path: string,
  token: string,
  errorMessage: string,
): Promise<Paged<T>> {
  const separator = path.includes("?") ? "&" : "?";
  const load = (page: number) =>
    request<Paged<T>>(
      `${path}${separator}page=${page}&page_size=${LIST_PAGE_SIZE}`,
      { token },
      errorMessage,
    );

  const first = await load(1);
  const items = [...first.items];

  for (let page = 2; items.length < first.total; page += 1) {
    const next = await load(page);

    if (next.items.length === 0) {
      break;
    }

    items.push(...next.items);
  }

  return { ...first, items, page: 1, page_size: items.length };
}
