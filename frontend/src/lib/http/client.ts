import axios, { type AxiosRequestConfig } from "axios";
import { toRequestError } from "./http-error";

const TIMEOUT = 12_000;

export type Params = Record<string, string | number | undefined>;

const http = axios.create({
  baseURL: "/api/v1/",
  adapter: "fetch",
  timeout: TIMEOUT,
  responseType: "json",
  fetchOptions: { cache: "no-store" },
});

http.interceptors.response.use(undefined, (error: unknown) =>
  Promise.reject(toRequestError(error)),
);

const signedBy = (token?: string): AxiosRequestConfig["headers"] =>
  token ? { Authorization: `Bearer ${token}` } : {};

export async function get<T>(path: string, token: string, params?: Params) {
  const { data } = await http.get<T>(path, {
    params,
    headers: signedBy(token),
  });
  return data;
}

export async function getPage<T>(path: string, token: string, params: Params) {
  const { data, headers } = await http.get<T[]>(path, {
    params,
    headers: signedBy(token),
  });
  return { rows: data, total: Number(headers["x-total-count"]) };
}

export async function post<T = unknown>(
  path: string,
  token?: string,
  body?: object,
) {
  const { data } = await http.post<T>(path, body, { headers: signedBy(token) });
  return data;
}

export async function openStream(
  path: string,
  token: string,
  signal: AbortSignal,
  lastEventId?: string,
) {
  const { data } = await http.get<ReadableStream<Uint8Array>>(path, {
    signal,
    timeout: 0,
    responseType: "stream",
    headers: {
      ...signedBy(token),
      Accept: "text/event-stream",
      ...(lastEventId && { "Last-Event-ID": lastEventId }),
    },
  });
  return data;
}
