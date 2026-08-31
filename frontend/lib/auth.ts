// NextAuth.js configuration with Google and Credentials providers
import NextAuth from "next-auth";
import Google from "next-auth/providers/google";
import Credentials from "next-auth/providers/credentials";
import { API_BASE } from "@/lib/api";

export const { handlers, signIn, signOut, auth } = NextAuth({
    providers: [
        Google({
            clientId: process.env.GOOGLE_CLIENT_ID!,
            clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
            authorization: {
                params: {
                    prompt: "consent",
                    access_type: "offline",
                    response_type: "code",
                },
            },
            checks: ["state"],
        }),
        Credentials({
            name: "Email",
            credentials: {
                email: { label: "Email", type: "email" },
                password: { label: "Password", type: "password" },
            },
            async authorize(credentials) {
                if (!credentials?.email || !credentials?.password) {
                    return null;
                }

                try {
                    const res = await fetch(`${API_BASE}/auth/login`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            email: credentials.email,
                            password: credentials.password,
                        }),
                    });

                    if (res.ok) {
                        const user = await res.json();
                        return {
                            id: user.email,
                            email: user.email,
                            name: user.email.split("@")[0],
                        };
                    }
                    return null;
                } catch {
                    return null;
                }
            },
        }),
    ],
    pages: {
        signIn: "/auth/signin",
    },
    callbacks: {
        async signIn({ user, account }) {
            // For Google OAuth, create/update user in backend
            if (account?.provider === "google" && user.email) {
                try {
                    await fetch(`${API_BASE}/auth/google`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            email: user.email,
                            google_id: account.providerAccountId,
                            name: user.name,
                        }),
                    });
                } catch (error) {
                    console.error("Failed to sync Google user:", error);
                }
            }
            return true;
        },
        async session({ session, token }) {
            if (session.user) {
                session.user.id = token.sub!;
            }
            return session;
        },
    },
    session: {
        strategy: "jwt",
    },
});
