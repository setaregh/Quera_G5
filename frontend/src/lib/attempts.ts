const attempts = new Map<string, string>();

export function attemptOf(userId: string, action: object) {
  const key = JSON.stringify([userId, action]);
  const id = attempts.get(key) ?? crypto.randomUUID();
  attempts.set(key, id);
  return { id, finish: () => attempts.delete(key) };
}
