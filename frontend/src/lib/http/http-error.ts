import { AxiosError, isAxiosError } from "axios";
import {
  codeMessages,
  CONNECTION_LOST,
  OFFLINE,
  REQUEST_FAILED,
  SERVER_FAILED,
  statusMessages,
  TOO_SLOW,
} from "./error-messages";

const FIRST_ERROR = 400;
const FIRST_SERVER_ERROR = 500;

const statusText = (status: number) =>
  statusMessages[status] ??
  (status >= FIRST_SERVER_ERROR ? SERVER_FAILED : REQUEST_FAILED);

export class HttpError extends Error {
  constructor(
    public status: number,
    code = "",
  ) {
    super(codeMessages[code] ?? statusText(status));
  }
}

export class ConnectionError extends Error {
  constructor(timedOut = false) {
    if (navigator.onLine === false) super(OFFLINE);
    else super(timedOut ? TOO_SLOW : CONNECTION_LOST);
  }
}

const isTimeout = ({ code }: AxiosError) =>
  code === AxiosError.ETIMEDOUT || code === AxiosError.ECONNABORTED;

export function toRequestError(error: unknown) {
  if (!isAxiosError<{ error?: { code?: string } } | null>(error)) return error;
  if (error.code === AxiosError.ERR_CANCELED) return error;
  const { response } = error;
  if (!response) return new ConnectionError(isTimeout(error));
  if (response.status < FIRST_ERROR) return error;
  return new HttpError(response.status, response.data?.error?.code);
}

export const isUnauthorized = (error: unknown) =>
  error instanceof HttpError && error.status === 401;

export const isRefused = (error: unknown) =>
  error instanceof HttpError &&
  error.status < FIRST_SERVER_ERROR &&
  error.status !== 401;

const isNotFound = (error: unknown) =>
  error instanceof HttpError && (error.status === 404 || error.status === 422);

export const nullIfMissing = <T>(answer: Promise<T>) =>
  answer.catch((error: unknown) => {
    if (isNotFound(error)) return null;
    throw error;
  });

export const errorText = (error: unknown) =>
  error instanceof HttpError || error instanceof ConnectionError
    ? error.message
    : REQUEST_FAILED;
