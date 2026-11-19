// Le client du serveur, pour toute l'interface : les adresses de l'API, et un seul endroit qui envoie, lit la réponse
// et ses erreurs (même quand elle n'est pas en JSON : page d'erreur d'un relais), et demande la connexion quand la
// session a expiré.

const segments = (pageId) => pageId.split("/").map(encodeURIComponent).join("/");

// /workspaces/<ws>/<rest> ; rest : la suite de l'adresse, déjà encodée (« search », « trash/purge »…).
export const workspaceUrl = (workspace, rest = "") => `/workspaces/${encodeURIComponent(workspace)}${rest ? `/${rest}` : ""}`;

// /workspaces/<ws>/<route>/<page> : la page, encodée morceau par morceau.
export const pageUrl = (workspace, route, pageId) => workspaceUrl(workspace, `${route}/${segments(pageId)}`);

// api(adresse, { method, body (envoyé en JSON) ou file (envoyé tel quel) }) : la réponse lue, ou une erreur
// { message, status }. onUnauthorized : la session est absente ou expirée (sauf pour la connexion elle-même).
export function createApi({ onUnauthorized = () => {} } = {}) {
  return async function api(path, { method = "GET", body, file } = {}) {
    const response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: file ?? (body === undefined ? undefined : JSON.stringify(body)),
    });
    const data = await read(response);
    if (response.status === 401 && path !== "/connexion") {
      onUnauthorized();
      throw Object.assign(new Error("Connexion requise."), { status: 401 });
    }
    if (!response.ok) {
      const message = typeof data?.detail === "string"
        ? data.detail
        : `Le serveur ne répond pas (${[response.status, response.statusText].filter(Boolean).join(" ")}).`;
      throw Object.assign(new Error(message), { status: response.status });
    }
    return data;
  };
}

// Le corps de la réponse : du JSON, ou rien (pas de contenu, ou une page d'erreur qui n'est pas du JSON).
async function read(response) {
  if (response.status === 204 || !(response.headers.get("content-type") ?? "").includes("json")) return null;
  try {
    return await response.json();
  } catch {
    return null;
  }
}
