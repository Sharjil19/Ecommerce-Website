# NexCart frontend

The NexCart frontend is a Next.js App Router application using TypeScript and Tailwind CSS. Its current home page is a storefront shell; it intentionally does not display sample products or call the backend automatically.

## Local setup

From `frontend/`:

```powershell
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. To check the project:

```powershell
npm run lint
npm run build
```

`NEXT_PUBLIC_API_BASE_URL` in `.env.local` is the backend's public base URL. `.env.example` contains a local development example. A variable prefixed with `NEXT_PUBLIC_` is included in browser-side code and is **not a secret**; never put credentials, JWT secrets, database credentials, or Razorpay secret keys in it. `.env.local` is ignored by Git.

## API client and types

The centralized client is `src/lib/api/client.ts`. It supports JSON `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` requests, optional explicit Bearer tokens, empty responses, and a consistent `ApiError` with the HTTP status and API detail. It does not store tokens or call endpoints automatically. Import the corresponding request/response interfaces from `src/types/`.

Example using a documented endpoint:

```ts
import { apiClient } from "@/lib/api/client";
import type { UserResponse } from "@/types/auth";

const profile = await apiClient.get<UserResponse>("/auth/me", {
  accessToken,
});
```

## Customer authentication

The customer authentication provider validates every saved session by calling `/auth/me` and accepts only profiles whose actual `role` is `"customer"`. Login stores the verified access token in `sessionStorage` for the current browser tab. This is a temporary frontend-only approach: JavaScript running on the page can read that token, so it remains exposed to XSS and is not equivalent to a secure HttpOnly cookie. No refresh-token or logout API is available; logout clears the tab's stored token locally.

## Integration limitations

- The backend currently has no public `GET /products` catalogue endpoint. The home page therefore shows an explicit integration placeholder, not sample products.
- The backend does not currently configure CORS. Browser requests from a different origin may require backend CORS configuration before frontend-to-backend integration works.
- Razorpay payment verification on the backend is authoritative. A browser payment callback alone must not be treated as proof that an order is paid.
- Authentication, catalogue browsing, checkout UI, payment UI, and customer/vendor/admin dashboards are not part of this foundation.

See the project-root `FRONTEND_API_DOCUMENTATION.md` for the verified backend endpoints, schemas, and access rules.
