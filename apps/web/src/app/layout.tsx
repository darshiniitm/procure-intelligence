import "./globals.css";
import type { ReactNode } from "react";

export const metadata = { title: "Procure Intelligence" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
