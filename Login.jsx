import { useState } from "react";
import { Button, Card, ErrorBox } from "../components/ui.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useAction } from "../services/hooks.js";

export default function Login() {
  const { signIn } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ email: "", password: "" });
  const submit = useAction(signIn);
  const registering = mode === "register";
  const update = (event) => setForm({ ...form, [event.target.name]: event.target.value });

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4">
      <h1 className="text-3xl font-semibold">Research Assistant</h1>
      <p className="mt-1 mb-5 text-sm text-muted">Answers from your own papers, with the page to prove it.</p>
      <Card>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            submit.run(mode, form);
          }}
        >
          <label className="block text-sm font-semibold">
            Email
            <input className="field mt-1" type="email" name="email" autoComplete="email" required value={form.email} onChange={update} />
          </label>
          <label className="block text-sm font-semibold">
            Password
            <input
              className="field mt-1"
              type="password"
              name="password"
              autoComplete={registering ? "new-password" : "current-password"}
              required
              minLength={registering ? 10 : 1}
              maxLength={128}
              value={form.password}
              onChange={update}
            />
          </label>
          {registering && <p className="text-xs text-muted">Use at least 10 characters.</p>}
          <ErrorBox message={submit.error} />
          <Button type="submit" className="w-full" disabled={submit.loading}>
            {registering ? "Create account" : "Sign in"}
          </Button>
        </form>
        <button
          type="button"
          className="mt-4 text-sm text-accent underline"
          onClick={() => {
            setMode(registering ? "login" : "register");
            submit.reset();
          }}
        >
          {registering ? "I already have an account" : "Create a new account"}
        </button>
      </Card>
    </main>
  );
}
