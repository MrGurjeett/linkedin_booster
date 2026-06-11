import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import VersionChecker from "../components/version-checker";
import AuthExpiryListener from "../components/AuthExpiryListener";
import { Toaster } from "react-hot-toast";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "BoostLink",
  description: "AI LinkedIn Outreach & Growth Engine",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `try{var t=localStorage.getItem('theme');if(t==='dark')document.documentElement.classList.add('dark');}catch(e){}`,
          }}
        />
      </head>
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        <AuthExpiryListener />
        <VersionChecker />
        <Toaster position="top-right" />
        {children}
      </body>
    </html>
  );
}
