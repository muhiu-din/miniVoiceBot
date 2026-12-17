import { Suspense } from "react";
import AuthTest from "./AuthTest";
import WebSocketAuthTest from "./WebSocketAuthTest";
import Link from "next/link";
import {
    Show,
    SignInButton,
    SignUpButton,
    UserButton
} from "@clerk/nextjs";

import VoiceBot from "./VoiceBot";
// import UserInfo from "./UserInfo";


export default function Home() {

    return (

        <main className="min-h-screen bg-zinc-950 text-white">

            <header className="flex items-center justify-between p-6 border-b border-zinc-800">

                <h1 className="text-xl font-semibold">

                    MiniVoiceBot

                </h1>


                <Suspense fallback={null}>

                    <Show when="signed-in">

                        <UserButton />

                    </Show>

                </Suspense>

            </header>


            <Suspense
                fallback={
                    <div className="flex items-center justify-center min-h-[80vh]">

                        Loading your session...

                    </div>
                }
            >

                <Show when="signed-out">

                    <section className="flex flex-col items-center justify-center min-h-[80vh] gap-6">

                        <h2 className="text-4xl font-bold">

                            Your Personal AI

                        </h2>


                        <p className="text-zinc-400 text-center">

                            Your knowledge. Your assistant.
                            Your private space.

                        </p>


                        <div className="flex gap-4">

                            <SignInButton mode="modal">

                                <button className="px-6 py-3 rounded-full bg-white text-black">

                                    Sign In

                                </button>

                            </SignInButton>


                            <SignUpButton mode="modal">

                                <button className="px-6 py-3 rounded-full bg-zinc-800">

                                    Create Account

                                </button>

                            </SignUpButton>

                        </div>

                    </section>

                </Show>


                <Show when="signed-in">
                   <div className="flex items-center gap-5">

        <Link

            href="/knowledge"

            className="text-sm text-zinc-400 hover:text-white"

        >

            Knowledge Base

        </Link>

        <UserButton />

    </div>

                    {/* <UserInfo /> */}
    <AuthTest />

    <WebSocketAuthTest />
    
                    <VoiceBot />

                </Show>

            </Suspense>

        </main>
    );
}