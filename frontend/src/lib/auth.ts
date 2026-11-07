import { User, UserManager, WebStorageStateStore } from "oidc-client-ts";
import { config } from "./config";

const mgrs: Record<string, UserManager> = {};

/** "/signup" shares the PKCE params of "/oauth2/authorize"; state lives in sessionStorage so the callback works with either manager. */
export function manager(page: "login" | "signup" = "login"): UserManager {
  if (mgrs[page]) return mgrs[page];
  const c = config();
  const base = `https://${c.cognitoDomain}`;
  return (mgrs[page] = new UserManager({
    authority: `https://cognito-idp.${c.region}.amazonaws.com/${c.cognitoPoolId}`,
    client_id: c.cognitoClientId,
    redirect_uri: `${window.location.origin}/callback`,
    response_type: "code",
    scope: "openid email profile aws.cognito.signin.user.admin",
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
    metadata: {
      issuer: `https://cognito-idp.${c.region}.amazonaws.com/${c.cognitoPoolId}`,
      authorization_endpoint: page === "signup" ? `${base}/signup` : `${base}/oauth2/authorize`,
      token_endpoint: `${base}/oauth2/token`,
      userinfo_endpoint: `${base}/oauth2/userInfo`,
    },
  }));
}

export const signIn = () => manager().signinRedirect();
export const signUp = () => manager("signup").signinRedirect();

export async function signOut() {
  const c = config();
  await manager().removeUser();
  window.location.href = `https://${c.cognitoDomain}/logout?client_id=${c.cognitoClientId}&logout_uri=${encodeURIComponent(window.location.origin + "/")}`;
}

export async function currentUser(): Promise<User | null> {
  const u = await manager().getUser();
  return u && !u.expired ? u : null;
}

/** Cognito groups ride on the access token; the id token also carries them. */
export function isAdmin(u: User | null): boolean {
  const g = (u?.profile as Record<string, unknown> | undefined)?.["cognito:groups"];
  return Array.isArray(g) && g.includes("admin");
}
