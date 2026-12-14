import { useState, useCallback, FC, JSX, useEffect, useRef } from "react";
import Webcam from "react-webcam";

interface WebcamFeedProps {
    showVideo: boolean;
    pauseDetected: boolean;
    updateVideo: () => void;
    updatePrediction: (data: string) => void;
    socketUrl?: string;
}

const CAPTURE_INTERVAL_MS = 100;
const MAX_CANVAS_WIDTH = 640;
const MAX_CANVAS_HEIGHT = 480;
const MAX_BUFFERED_BYTES = 1_000_000;
const RECONNECT_BASE_MS = 500;
const RECONNECT_MAX_MS = 8_000;
const VIDEO_CONSTRAINTS: MediaTrackConstraints = {
    width: { ideal: 640 },
    height: { ideal: 480 },
    facingMode: "user",
};

const resolveSocketUrl = (rawUrl?: string): string => {
    const raw = rawUrl?.trim();
    const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";

    if (!raw) {
        return `${wsProtocol}//${window.location.host}/predict`;
    }
    if (/^wss?:\/\//i.test(raw)) {
        return raw;
    }
    if (/^https?:\/\//i.test(raw)) {
        return raw.replace(/^http/i, "ws");
    }
    if (raw.startsWith("/")) {
        return new URL(raw, `${wsProtocol}//${window.location.host}`).toString();
    }
    return `${wsProtocol}//${raw}`;
};

const WebcamFeed: FC<WebcamFeedProps> = ({
    showVideo,
    pauseDetected,
    updateVideo,
    updatePrediction,
    socketUrl,
}): JSX.Element => {
    const [isWebcamAvailable, setIsWebcamAvailable] = useState(true);
    const [socketStatus, setSocketStatus] = useState<string>(
        "Press start video to begin",
    );

    const webcamRef = useRef<Webcam>(null);
    const socketRef = useRef<WebSocket | null>(null);
    const canvasRef = useRef<HTMLCanvasElement | null>(null);
    const predictionRef = useRef(updatePrediction);
    const frameBusyRef = useRef(false);

    useEffect(() => {
        predictionRef.current = updatePrediction;
    }, [updatePrediction]);

    const handleUserMediaError = useCallback(() => {
        setIsWebcamAvailable(false);
        updateVideo();
    }, [updateVideo]);

    const captureFrame = useCallback(() => {
        if (document.hidden) return;

        const socket = socketRef.current;
        if (!socket || socket.readyState !== WebSocket.OPEN) return;
        if (
            socket.bufferedAmount > MAX_BUFFERED_BYTES ||
            frameBusyRef.current
        ) {
            return;
        }

        const video = webcamRef.current?.video;
        if (!video || video.readyState < 2 || !video.videoWidth) return;

        const canvas =
            canvasRef.current ?? (canvasRef.current = document.createElement("canvas"));
        const scale = Math.min(
            MAX_CANVAS_WIDTH / video.videoWidth,
            MAX_CANVAS_HEIGHT / video.videoHeight,
            1,
        );
        const width = Math.max(1, Math.round(video.videoWidth * scale));
        const height = Math.max(1, Math.round(video.videoHeight * scale));

        if (canvas.width !== width) canvas.width = width;
        if (canvas.height !== height) canvas.height = height;

        const context = canvas.getContext("2d");
        if (!context) return;

        context.drawImage(video, 0, 0, width, height);
        frameBusyRef.current = true;

        canvas.toBlob(
            (blob) => {
                if (!blob) {
                    frameBusyRef.current = false;
                    return;
                }

                blob.arrayBuffer()
                    .then((buffer) => {
                        const activeSocket = socketRef.current;
                        if (
                            activeSocket === socket &&
                            activeSocket.readyState === WebSocket.OPEN &&
                            activeSocket.bufferedAmount <= MAX_BUFFERED_BYTES
                        ) {
                            activeSocket.send(buffer);
                        }
                    })
                    .catch(() => undefined)
                    .finally(() => {
                        frameBusyRef.current = false;
                    });
            },
            "image/webp",
            0.7,
        );
    }, []);

    useEffect(() => {
        if (!showVideo || pauseDetected) {
            setSocketStatus(
                showVideo ? "Detection paused" : "Press start video to begin",
            );
            return;
        }

        let disposed = false;
        let socket: WebSocket | null = null;
        let retryTimer: number | null = null;
        let captureTimer: number | null = null;
        let attempt = 0;

        const clearCapture = () => {
            if (captureTimer !== null) {
                window.clearInterval(captureTimer);
                captureTimer = null;
            }
            frameBusyRef.current = false;
        };

        function scheduleReconnect() {
            if (disposed) return;

            const jitter = 0.8 + Math.random() * 0.4;
            const delay = Math.min(
                RECONNECT_MAX_MS,
                RECONNECT_BASE_MS * 2 ** attempt,
            ) * jitter;
            attempt += 1;

            setSocketStatus(
                `Disconnected — retrying in ${(delay / 1000).toFixed(1)}s`,
            );
            retryTimer = window.setTimeout(connect, delay);
        }

        function connect() {
            if (disposed) return;
            retryTimer = null;
            setSocketStatus(
                attempt === 0 ?
                    "Connecting…"
                :   `Reconnecting (attempt ${attempt})…`,
            );

            let nextSocket: WebSocket;
            try {
                nextSocket = new WebSocket(resolveSocketUrl(socketUrl));
            } catch {
                setSocketStatus("Invalid backend WebSocket URL");
                return;
            }
            socket = nextSocket;
            socketRef.current = nextSocket;

            nextSocket.onopen = () => {
                if (disposed || socketRef.current !== nextSocket) return;
                attempt = 0;
                setSocketStatus("Connected — detecting");
                clearCapture();
                captureTimer = window.setInterval(
                    captureFrame,
                    CAPTURE_INTERVAL_MS,
                );
            };

            nextSocket.onmessage = (event) => {
                if (disposed || socketRef.current !== nextSocket) return;
                if (typeof event.data === "string") {
                    predictionRef.current(event.data);
                }
            };

            nextSocket.onerror = () => {
                if (disposed) return;
                setSocketStatus("Connection error");
            };

            nextSocket.onclose = () => {
                if (socketRef.current === nextSocket) {
                    socketRef.current = null;
                }
                clearCapture();
                if (disposed) return;
                scheduleReconnect();
            };
        }

        connect();

        return () => {
            disposed = true;
            clearCapture();
            if (retryTimer !== null) {
                window.clearTimeout(retryTimer);
            }
            socketRef.current = null;
            if (
                socket &&
                (socket.readyState === WebSocket.OPEN ||
                    socket.readyState === WebSocket.CONNECTING)
            ) {
                socket.close(1000, "stopped");
            }
            socket = null;
        };
    }, [socketUrl, showVideo, pauseDetected, captureFrame]);

    const retryCamera = useCallback(() => {
        setIsWebcamAvailable(true);
        if (!showVideo) updateVideo();
    }, [showVideo, updateVideo]);

    return (
        <>
            {isWebcamAvailable && showVideo ?
                <Webcam
                    audio={false}
                    height={480}
                    width={640}
                    mirrored={true}
                    onUserMediaError={handleUserMediaError}
                    ref={webcamRef}
                    disablePictureInPicture={true}
                    videoConstraints={VIDEO_CONSTRAINTS}
                    className="w-full aspect-video bg-background/40 border rounded-2xl"
                />
            :   <div className="w-full bg-background/40 border aspect-video flex flex-col gap-3 justify-center items-center rounded-2xl">
                    <p className="capitalize text-md sm:text-2xl tracking-wide">
                        no video feed available
                    </p>
                    {!isWebcamAvailable && (
                        <button
                            type="button"
                            onClick={retryCamera}
                            className="px-4 py-2 rounded-xl border border-black bg-black text-white text-sm sm:text-base"
                        >
                            Retry camera
                        </button>
                    )}
                </div>
            }
            <p
                aria-live="polite"
                className="text-lg sm:text-xl tracking-wide mt-4 w-full rounded-2xl py-2 px-4"
            >
                <span className="capitalize font-semibold">status: </span>{" "}
                {socketStatus}
            </p>
        </>
    );
};

export default WebcamFeed;
