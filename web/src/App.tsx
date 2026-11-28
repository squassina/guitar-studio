import { useEffect, useState, type FormEvent } from "react";
import { MusicFolders } from "./MusicFolders";

type State = "loading" | "setup" | "login" | "ready";

export function App() {
  const [state, setState] = useState<State>("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/auth")
      .then((r) => r.json())
      .then((s: { configured: boolean; authenticated: boolean }) =>
        setState(s.authenticated ? "ready" : s.configured ? "login" : "setup"),
      );
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = form.get("password");
    if (state === "setup" && password !== form.get("confirm")) {
      setError("As senhas não conferem.");
      return;
    }
    const r = await fetch(state === "setup" ? "/api/auth/setup" : "/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    if (r.ok) setState("ready");
    else if (r.status === 409) setState("login");
    else setError(state === "setup" ? "Use pelo menos 8 caracteres." : "Senha incorreta.");
  }

  if (state === "loading") return <p>Carregando…</p>;
  if (state === "ready")
    return (
      <main>
        <h1>Guitar Studio</h1>
        <MusicFolders />
      </main>
    );

  const setup = state === "setup";
  return (
    <main>
      <h1>Guitar Studio</h1>
      <form onSubmit={submit}>
        {setup && <p>Primeiro acesso: crie a senha que protegerá o Guitar Studio na sua rede.</p>}
        <label>
          Senha{" "}
          <input
            name="password"
            type="password"
            minLength={8}
            required
            autoFocus
            autoComplete={setup ? "new-password" : "current-password"}
          />
        </label>
        {setup && (
          <label>
            Confirme a senha{" "}
            <input name="confirm" type="password" minLength={8} required autoComplete="new-password" />
          </label>
        )}
        <button type="submit">{setup ? "Criar senha" : "Entrar"}</button>
        {error && <p role="alert">{error}</p>}
      </form>
    </main>
  );
}
