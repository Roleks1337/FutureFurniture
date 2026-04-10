import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

export const metadata: Metadata = {
  title: "CAD Assembly — Instrukcje montażu w stylu IKEA",
  description:
    "Wgraj plik STEP/STP i uzyskaj automatycznie wygenerowaną instrukcję montażu mebla z wizualizacją 3D i rysunkami technicznymi.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pl">
      <body className={`${inter.variable} font-sans antialiased`}>
        {children}
      </body>
    </html>
  );
}
