const key = "support:return-route";
const lifetime = 10 * 60 * 1000;

export function safeReturnRoute(value: string) {
  if (
    !value.startsWith("/") ||
    value.startsWith("//") ||
    Array.from(value).some(
      (character) => character <= " " || character === "\\",
    )
  )
    return "/";
  try {
    const target = new URL(value, location.origin);
    if (
      target.origin !== location.origin ||
      !/^\/(?:$|(?:calls|complaints|reviews|tickets|department|admin|analytics|profile)(?:\/|$))/.test(
        target.pathname,
      )
    )
      return "/";
    return target.pathname + target.search + target.hash;
  } catch {
    return "/";
  }
}

export function rememberReturnRoute(value: string) {
  sessionStorage.setItem(
    key,
    JSON.stringify({
      route: safeReturnRoute(value),
      expires: Date.now() + lifetime,
    }),
  );
}

export function takeReturnRoute() {
  const saved = sessionStorage.getItem(key);
  sessionStorage.removeItem(key);
  if (!saved) return "/";
  try {
    const { route, expires } = JSON.parse(saved);
    return typeof route === "string" &&
      typeof expires === "number" &&
      expires > Date.now()
      ? safeReturnRoute(route)
      : "/";
  } catch {
    return "/";
  }
}
