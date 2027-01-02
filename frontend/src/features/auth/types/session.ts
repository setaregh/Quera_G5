export type User = {
  id: string;
  full_name: string;
  username: string;
  role: "operator" | "passenger";
};

export type Session = { user: User; token: string; expires: number };
