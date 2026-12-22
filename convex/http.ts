import { httpRouter } from "convex/server";
import { httpAction } from "./_generated/server";
import { checkBackendKey } from "./lib";

// Durable storage for generated ad images, backed by Convex file storage.
//
// Why this exists: the container previously wrote images to its local disk
// (adpilot/gallery.py), but Cloudflare containers are ephemeral — the files vanished
// when the container recycled, so campaigns lost their pictures. Convex file storage is
// durable, so images persist for the life of the deployment.
//
// Flow: the Python backend POSTs the raw image bytes to /storeImage (server-to-server,
// at this deployment's .convex.site URL) and gets back a storage id; it serves them back
// to the browser through its own /gallery/<id> path, fetching the bytes from /getImage.
// The browser never sees this backend, so the storage layer stays hidden.
//
// Auth mirrors lib.ts::assertBackend and FAILS CLOSED: the x-adpilot-key header must
// match ADPILOT_BACKEND_KEY (constant-time). With no key configured every request is
// refused (503) unless ADPILOT_ALLOW_OPEN_STORE=1 is set for local development.
const http = httpRouter();

function denied(request: Request): Response | null {
  const r = checkBackendKey(request.headers.get("x-adpilot-key"));
  if (r === "ok") return null;
  if (r === "misconfigured") return new Response("server misconfigured", { status: 503 });
  return new Response("unauthorized", { status: 401 });
}

http.route({
  path: "/storeImage",
  method: "POST",
  handler: httpAction(async (ctx, request) => {
    const no = denied(request);
    if (no) return no;
    const blob = await request.blob();
    if (!blob || blob.size === 0) return new Response("empty body", { status: 400 });
    const id = await ctx.storage.store(blob);
    return new Response(JSON.stringify({ id }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }),
});

http.route({
  path: "/getImage",
  method: "GET",
  handler: httpAction(async (ctx, request) => {
    const no = denied(request);
    if (no) return no;
    const id = new URL(request.url).searchParams.get("id");
    if (!id) return new Response("missing id", { status: 400 });
    let blob: Blob | null = null;
    try {
      blob = await ctx.storage.get(id);
    } catch {
      return new Response("not found", { status: 404 }); // malformed / unknown id
    }
    if (!blob) return new Response("not found", { status: 404 });
    return new Response(blob, {
      status: 200,
      headers: {
        "Content-Type": "image/png",
        // Shared storage also carries tenant video and private voice references.
        "Cache-Control": "private, no-store",
      },
    });
  }),
});

export default http;
