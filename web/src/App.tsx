import { useEffect, useState, type FormEvent } from "react";
import { MusicFolders } from "./MusicFolders";

type State = "loading" | "login" | "ready";

export function App() {
  const [state, setState] = useState<State>("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/session").then((r) => setState(r.ok ? "ready" : "login"));
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = new FormData(event.currentTarget).get("token");
    const r = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    });
    if (r.ok) setState("ready");
    else setError("Token inválido.");
  }

  if (state === "loading") return <p>Carregando…</p>;
  if (state === "login")
    return (
      <form onSubmit={login}>
        <h1>Guitar Studio</h1>
        <label>
          Token de acesso <input name="token" type="password" required autoFocus />
        </label>
        <button type="submit">Entrar</button>
        {error && <p role="alert">{error}</p>}
      </form>
    );
  return (
    <main>
      <h1>Guitar Studio</h1>
      <MusicFolders />
    </main>
  );
}
