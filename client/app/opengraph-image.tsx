import { ImageResponse } from "next/og";

export const alt = "SecureOps — AI Website Vulnerability Scanning Platform";
export const size = {
  width: 1200,
  height: 630,
};
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: "72px",
          background: "#0b1120",
          color: "#f8fafc",
          fontFamily: "sans-serif",
        }}
      >
        <div
          style={{
            fontSize: 24,
            letterSpacing: "0.14em",
            textTransform: "uppercase",
            color: "#38bdf8",
            marginBottom: 20,
          }}
        >
          SecureOps
        </div>
        <div
          style={{
            fontSize: 56,
            fontWeight: 700,
            lineHeight: 1.15,
            maxWidth: 960,
            marginBottom: 24,
          }}
        >
          AI Website Vulnerability Scanning Platform
        </div>
        <div
          style={{
            fontSize: 28,
            lineHeight: 1.4,
            color: "#94a3b8",
            maxWidth: 920,
          }}
        >
          Frontend, backend, and browser automation security checks with
          OWASP-oriented findings and copyable remediation prompts.
        </div>
      </div>
    ),
    {
      ...size,
    },
  );
}
