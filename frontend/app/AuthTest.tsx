"use client";

import { useAuth } from "@clerk/nextjs";

import { useState } from "react";


export default function AuthTest() {

    const { getToken, isLoaded, isSignedIn } = useAuth();

    const [result, setResult] =
        useState<object | null>(null);

    const [loading, setLoading] =
        useState(false);


    async function testBackend() {

        setLoading(true);

        try {

            const token = await getToken({
    skipCache: true
});

            if (!token) {

                throw new Error(
                    "No session token available"
                );
            }


            const response = await fetch(

                `${process.env.NEXT_PUBLIC_API_URL}/me`,

                {
                    headers: {

                        Authorization:
                            `Bearer ${token}`
                    },

                    cache: "no-store"
                }
            );


            const data = await response.json();


            setResult({

                status: response.status,

                data
            });


        } catch (error) {

            setResult({

                error: String(error)
            });


        } finally {

            setLoading(false);
        }
    }


    if (!isLoaded || !isSignedIn) {

        return null;
    }


    return (

        <section className="p-6">

            <button

                onClick={testBackend}

                disabled={loading}

                className="bg-blue-600 text-white px-5 py-3 rounded-lg disabled:opacity-50"

            >

                {loading

                    ? "Verifying..."

                    : "Test Backend Authentication"}

            </button>


            {result && (

                <pre className="mt-4 p-4 bg-zinc-900 text-green-400 rounded-lg overflow-auto">

                    {JSON.stringify(
                        result,
                        null,
                        2
                    )}

                </pre>

            )}

        </section>
    );
}