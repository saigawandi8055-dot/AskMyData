import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AskMyData — Ask your data. It asks back when it's unsure.",
  description:
    "Upload CSV or Excel files, ask questions in plain English, get safe SQL, charts, and a learning business glossary.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-offWhite text-navy font-sans">{children}</body>
    </html>
  );
}
