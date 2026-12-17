"use client";

import { useAuth } from "@clerk/nextjs";

import {
    useState,
    useRef,
    useEffect
} from "react";


export default function WebSocketAuthTest() {

    const { getToken } = useAuth();

    const socketRef = useRef<WebSocket | null>(null);

    const timerRef = useRef<
        ReturnType<typeof setTimeout> | null
    >(null);

    const [logs, setLogs] = useState<string[]>([]);


    function log(message: string) {

        setLogs(previous => [
            ...previous,
            message
        ]);
    }


    function disconnect() {

        if (timerRef.current) {

            clearTimeout(timerRef.current);

            timerRef.current = null;
        }

        socketRef.current?.close();

        socketRef.current = null;
    }


    useEffect(() => {

        return disconnect;

    }, []);


    async function sendToken(

        socket: WebSocket,

        type: "auth" | "reauth"

    ) {

        try {

            const token = await getToken({
                skipCache: true
            });


            if (
                socketRef.current !== socket ||
                socket.readyState !== WebSocket.OPEN
            ) {

                return;
            }


            if (!token) {

                socket.close();

                return;
            }


            socket.send(JSON.stringify({

                type,

                token
            }));


        } catch {

            log("Unable to obtain session token");

            socket.close();
        }
    }


    function scheduleRefresh(

        socket: WebSocket,

        expiresAt: number

    ) {

        if (timerRef.current) {

            clearTimeout(timerRef.current);
        }


        const delay = Math.max(

            0,

            expiresAt * 1000 - Date.now() - 15000
        );


        timerRef.current = setTimeout(() => {

            void sendToken(socket, "reauth");

        }, delay);
    }


    function connect() {

        disconnect();

        setLogs([]);


        const socket = new WebSocket(

            "ws://127.0.0.1:8000/ws/auth-test"
        );


        socketRef.current = socket;


        socket.onopen = () => {

            log("WebSocket connected");

            void sendToken(socket, "auth");
        };


        socket.onmessage = (event) => {

            if (socketRef.current !== socket) {

                return;
            }


            const message = JSON.parse(event.data);


            log(JSON.stringify(message, null, 2));


            if (

                message.type === "authenticated" ||

                message.type === "reauthenticated"

            ) {

                scheduleRefresh(
                    socket,
                    message.expires_at
                );


                socket.send(JSON.stringify({

                    type: "ping"
                }));
            }
        };


        socket.onclose = (event) => {

            if (socketRef.current !== socket) {

                return;
            }


            if (timerRef.current) {

                clearTimeout(timerRef.current);

                timerRef.current = null;
            }


            socketRef.current = null;

            log(`Disconnected: ${event.code}`);
        };


        socket.onerror = () => {

            log("WebSocket connection error");
        };
    }


    return (

        <section className="p-6 space-y-4">

            <div className="flex gap-3">

                <button

                    onClick={connect}

                    className="bg-blue-600 px-4 py-2 rounded"

                >

                    Test WebSocket Authentication

                </button>


                <button

                    onClick={disconnect}

                    className="bg-red-600 px-4 py-2 rounded"

                >

                    Disconnect

                </button>

            </div>


            <pre className="bg-zinc-900 p-4 rounded text-green-400 overflow-auto">

                {logs.join("\n\n")}

            </pre>

        </section>
    );
}