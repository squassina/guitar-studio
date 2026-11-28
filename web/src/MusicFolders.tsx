import { useEffect, useState } from "react";

type Listing = { path: string; dirs: string[] };
type Folders = { folders: string[]; suggested: string[] };

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json() as Promise<T>;
}

const join = (base: string, name: string) => (base ? `${base}/${name}` : name);
const parent = (path: string) => path.split("/").slice(0, -1).join("/");

export function MusicFolders() {
  const [folders, setFolders] = useState<string[]>([]);
  const [suggested, setSuggested] = useState<string[]>([]);
  const [listing, setListing] = useState<Listing | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Folders>("/api/settings/music-folders").then((r) => {
      setFolders(r.folders);
      setSuggested(r.suggested);
    });
    api<Listing>("/api/fs").then(setListing);
  }, []);

  function browse(path: string) {
    setError("");
    api<Listing>(`/api/fs?path=${encodeURIComponent(path)}`)
      .then(setListing)
      .catch(() => setError("Não foi possível abrir esta pasta."));
  }

  async function save(next: string[]) {
    const r = await api<Folders>("/api/settings/music-folders", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folders: next }),
    });
    setFolders(r.folders);
    setSuggested(r.suggested);
  }

  return (
    <section>
      <h2>Pastas de música</h2>
      {folders.length === 0 ? (
        <>
          {suggested.map((s) => (
            <p key={s}>
              <button type="button" onClick={() => save([s])}>
                Usar ~/{s}
              </button>
            </p>
          ))}
          <p>
            {suggested.length
              ? "Ou escolha outra pasta abaixo."
              : "Navegue abaixo e adicione a pasta onde ficam suas músicas."}
          </p>
        </>
      ) : (
        <ul>
          {folders.map((f) => (
            <li key={f}>
              ~/{f}{" "}
              <button type="button" onClick={() => save(folders.filter((x) => x !== f))}>
                Remover
              </button>
            </li>
          ))}
        </ul>
      )}

      {listing && (
        <div>
          <p>
            <strong>~/{listing.path}</strong>{" "}
            <button
              type="button"
              disabled={folders.includes(listing.path)}
              onClick={() => save([...folders, listing.path])}
            >
              Adicionar esta pasta
            </button>
          </p>
          {error && <p role="alert">{error}</p>}
          <ul>
            {listing.path && (
              <li>
                <button type="button" onClick={() => browse(parent(listing.path))}>
                  .. (voltar)
                </button>
              </li>
            )}
            {listing.dirs.map((d) => (
              <li key={d}>
                <button type="button" onClick={() => browse(join(listing.path, d))}>
                  {d}/
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
