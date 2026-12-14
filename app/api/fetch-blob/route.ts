import { NextResponse } from "next/server";
import { isPrivateHost } from "../../../lib/net-guard";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 30;

/** GET /api/fetch-blob?url=... -> { ok, dataUrl, contentType }
 *
 * Server-side image download for bottle shots. Any public https host
 * is allowed (producer/retailer pages vary), but private/loopback/
 * link-local hosts are refused, redirects are followed manually with
 * every hop re-validated (https only, max 3), the body is streamed
 * with a hard 12 MB cap, and the bytes must actually look like an
 * image (magic-byte sniff, not just a trusted Content-Type header).
 * 14 Dec 2026 hardening: previously redirect:"follow" happily
 * followed an https URL down to http://127.0.0.1. */
const MAX_BYTES = 12 * 1024 * 1024;

function sniffImage(buf: Buffer): string | null {
  if (buf.length < 12) return null;
  if (buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff) return "image/jpeg";
  if (buf.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])))
    return "image/png";
  if (buf.subarray(0, 4).toString("ascii") === "GIF8") return "image/gif";
  if (buf.subarray(0, 4).toString("ascii") === "RIFF" &&
      buf.subarray(8, 12).toString("ascii") === "WEBP") return "image/webp";
  if (buf.subarray(4, 8).toString("ascii") === "ftyp" &&
      /avif|avis|heic|heix|mif1/.test(buf.subarray(8, 12).toString("ascii")))
    return "image/avif";
  const head = buf.subarray(0, 256).toString("utf8").trimStart();
  if (head.startsWith("<svg") || (head.startsWith("<?xml") && head.includes("<svg")))
    return "image/svg+xml";
  return null;
}

function publicHttps(u: URL): boolean {
  return u.protocol === "https:" &&
    (!u.port || u.port === "443") &&
    !u.username && !u.password &&
    !isPrivateHost(u.hostname);
}

export async function GET(req: Request) {
  const url = new URL(req.url).searchParams.get("url");
  if (!url) return NextResponse.json({ error: "Missing url" }, { status: 400 });
  let target: URL;
  try {
    target = new URL(url);
  } catch {
    return NextResponse.json({ error: "Bad url" }, { status: 400 });
  }
  if (!publicHttps(target)) {
    return NextResponse.json({ error: "Only public https images allowed" }, { status: 403 });
  }
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 20000);
  try {
    let current = target;
    let r: Response | null = null;
    for (let hop = 0; hop <= 3; hop++) {
      r = await fetch(current.href, { signal: ctl.signal, redirect: "manual" });
      if (r.status >= 300 && r.status < 400) {
        const loc = r.headers.get("location");
        if (!loc || hop === 3) {
          return NextResponse.json({ ok: false, error: "Too many redirects" }, { status: 502 });
        }
        const next = new URL(loc, current);
        if (!publicHttps(next)) {
          return NextResponse.json({ ok: false, error: "Redirect refused" }, { status: 403 });
        }
        current = next;
        continue;
      }
      break;
    }
    if (!r || !r.ok || !r.body) {
      return NextResponse.json(
        { ok: false, error: "HTTP " + (r ? r.status : "?") }, { status: 502 });
    }
    const declared = Number(r.headers.get("content-length") || 0);
    if (declared > MAX_BYTES) {
      return NextResponse.json({ ok: false, error: "Image too large" }, { status: 502 });
    }
    const chunks: Buffer[] = [];
    let total = 0;
    const reader = r.body.getReader();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.length;
      if (total > MAX_BYTES) {
        await reader.cancel().catch(() => {});
        return NextResponse.json({ ok: false, error: "Image too large" }, { status: 502 });
      }
      chunks.push(Buffer.from(value));
    }
    const buf = Buffer.concat(chunks);
    if (buf.length < 2500) {
      return NextResponse.json({ ok: false, error: "Image size out of range" }, { status: 502 });
    }
    const contentType = sniffImage(buf);
    if (!contentType) {
      return NextResponse.json({ ok: false, error: "Not an image" }, { status: 502 });
    }
    const dataUrl = `data:${contentType};base64,${buf.toString("base64")}`;
    return NextResponse.json({ ok: true, dataUrl, contentType });
  } catch (e) {
    console.error("[wine-cellar] fetch-blob failed:", e);
    return NextResponse.json({ ok: false, error: "Fetch failed" }, { status: 502 });
  } finally {
    clearTimeout(timer);
  }
}
