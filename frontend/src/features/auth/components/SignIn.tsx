import type { FormEvent } from "react";
import { Route } from "lucide-react";
import { Brand } from "@/components/Brand";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Alert } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { Input } from "@/components/ui/input";

export function SignIn({
  busy,
  notice,
  onSignIn,
}: {
  busy: boolean;
  notice: string;
  onSignIn: (username: string, password: string) => Promise<void>;
}) {
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await onSignIn(
      String(data.get("username")).trim(),
      String(data.get("password")),
    );
  }

  return (
    <main
      className="grid min-h-dvh place-items-center bg-[radial-gradient(ellipse_at_top_right,#d6efea,transparent_65%)] p-[5vw]"
      id="main-content"
    >
      <section className="grid w-[min(900px,100%)] overflow-hidden rounded-[26px] bg-surface shadow-[0_20px_80px_#12354e15] sign-in:grid-cols-[1.1fr_1fr]">
        <div className="flex flex-col content-center justify-between gap-3.5 bg-[#113749] bg-[radial-gradient(circle_at_5%_95%,#12766d,transparent_65%)] p-[clamp(24px,5vw,64px)] text-white sign-in:gap-16">
          <Brand className="[&_svg]:text-[#8ee3c6]" />
          <div>
            <Route
              className="hidden text-[#8ee3c6] sign-in:block"
              size={88}
              strokeWidth={1.2}
              aria-hidden="true"
            />
            <p className="text-page font-bold sign-in:mt-6 sign-in:mb-2">
              چیزی در سفر جا گذاشتید؟
            </p>
            <p>سفرتان را انتخاب کنید و پیگیری را از همان‌جا شروع کنید.</p>
          </div>
          <span className="hidden text-sm text-[#bcdfdc] sign-in:block">
            سامانهٔ پیگیری وسایل جامانده
          </span>
        </div>
        <form
          className="grid content-center gap-5 p-[clamp(24px,5vw,64px)]"
          onSubmit={handleSubmit}
          aria-labelledby="sign-in-title"
        >
          <h1 className="text-page font-bold" id="sign-in-title" tabIndex={-1}>
            ورود به حساب
          </h1>
          <Field label="نام کاربری">
            <Input
              controlSize="sm"
              autoComplete="username"
              name="username"
              required
              maxLength={150}
              dir="auto"
            />
          </Field>
          <Field label="رمز عبور">
            <Input
              controlSize="sm"
              type="password"
              name="password"
              autoComplete="current-password"
              required
              maxLength={1024}
              dir="ltr"
            />
          </Field>
          {notice && <Alert>{notice}</Alert>}
          <Button type="submit" disabled={busy}>
            {busy && <Spinner className="text-current" />}
            {busy ? "در حال ورود…" : "ورود"}
          </Button>
          <p role="status" className="sr-only">
            {busy ? "در حال ورود…" : ""}
          </p>
        </form>
      </section>
    </main>
  );
}
