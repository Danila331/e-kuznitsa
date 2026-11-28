import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Sirius — студия рекомендаций",
  description: "Интерактивный прототип рекомендаций в личном кабинете Softline",
};

export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="ru"><body>{children}</body></html>;
}
