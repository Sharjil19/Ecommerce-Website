import type { UserRole } from "@/types/auth";

const INTERNAL_ORIGIN = "https://nexcart.invalid";
const CUSTOMER_PATHS = [
  "/",
  "/products",
  "/cart",
  "/checkout",
  "/account",
  "/orders",
];

export function getRoleHome(role: UserRole): string {
  if (role === "vendor") {
    return "/vendor";
  }
  if (role === "admin") {
    return "/admin";
  }
  return "/products";
}

function isWithinPath(pathname: string, root: string): boolean {
  return pathname === root || pathname.startsWith(`${root}/`);
}

export function getSafeReturnPath(
  returnTo: string | null,
  role: UserRole,
): string | null {
  if (
    !returnTo ||
    !returnTo.startsWith("/") ||
    returnTo.startsWith("//") ||
    returnTo.includes("\\") ||
    /[\u0000-\u001f]/.test(returnTo)
  ) {
    return null;
  }

  let destination: URL;
  try {
    destination = new URL(returnTo, INTERNAL_ORIGIN);
  } catch {
    return null;
  }

  if (destination.origin !== INTERNAL_ORIGIN) {
    return null;
  }

  const allowed =
    role === "vendor"
      ? isWithinPath(destination.pathname, "/vendor")
      : role === "admin"
        ? isWithinPath(destination.pathname, "/admin")
        : CUSTOMER_PATHS.some((path) =>
            path === "/"
              ? destination.pathname === path
              : isWithinPath(destination.pathname, path),
          );

  if (!allowed || ["/login", "/register"].includes(destination.pathname)) {
    return null;
  }

  return `${destination.pathname}${destination.search}${destination.hash}`;
}

export function getPostLoginPath(
  role: UserRole,
  returnTo: string | null,
): string {
  return getSafeReturnPath(returnTo, role) ?? getRoleHome(role);
}
