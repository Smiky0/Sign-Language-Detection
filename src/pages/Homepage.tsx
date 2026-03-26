import { useState } from "react";
import WebcamFeed from "../components/WebcamFeed";
import Button from "../components/Button";
import { FaVideo, FaVideoSlash } from "react-icons/fa6";
import { MdClearAll } from "react-icons/md";
import { HiBackspace } from "react-icons/hi";
import { TiTick } from "react-icons/ti";
import Toggle from "../components/Toogle";

export default function Homepage() {
    const [showDetectedText, setDetectedText] = useState<string>("");
    const [showVideo, setShowVideo] = useState<boolean>(false);
    const [pauseDetected, setPauseDetection] = useState<boolean>(false);
    const geminiApiKey = import.meta.env.VITE_GEMINI_API_KEY;
    const geminiModel = import.meta.env.VITE_GEMINI_MODEL || "gemini-1.5-flash";
    const handleHandDetection = (data: boolean) => {
        setPauseDetection(data);
    };
    const handleShowVideo = () => {
        setShowVideo((prev) => !prev);
    };
    const handleDetectedWord = (predictedText: string) => {
        setDetectedText((prevText) => prevText + predictedText);
    };
    const handleBackspace = () => {
        setDetectedText((prevText) => prevText.slice(0, -1));
    };

    const clearPredictedWords = () => {
        setDetectedText("");
    };

    const handleAutoCorrect = async () => {
        if (showDetectedText.trim().length === 0) return;
        if (!geminiApiKey) return;

        const prompt = `${import.meta.env.VITE_GEMINI_PROMPT}. Input: ${showDetectedText}`;

        try {
            const response = await fetch(
                `https://generativelanguage.googleapis.com/v1beta/models/${geminiModel}:generateContent?key=${geminiApiKey}`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                    },
                    body: JSON.stringify({
                        contents: [
                            {
                                parts: [{ text: prompt }],
                            },
                        ],
                        generationConfig: {
                            temperature: 0.6,
                            maxOutputTokens: 128,
                        },
                    }),
                },
            );

            if (!response.ok) {
                return;
            }

            const data = await response.json();
            const correctedText =
                data?.candidates?.[0]?.content?.parts?.[0]?.text;

            if (
                typeof correctedText === "string" &&
                correctedText.trim().length > 0
            ) {
                setDetectedText(correctedText.trim());
            }
        } catch {
            // Keep current text unchanged if autocorrect request fails.
        }
    };

    return (
        <>
            <div className="flex flex-col lg:flex-row justify-center gap-0 md:gap-8 px-4 sm:px-10">
                <div className="flex-3 mb-4 w-full bg-white/90 border p-2 sm:p-4 rounded-2xl">
                    <div className="capitalize flex flex-col sm:flex-row justify-between items-center rounded-2xl mb-2 sm:mb-4 bg-transparent">
                        <Toggle
                            label="Hand prediction"
                            onChange={() => setPauseDetection(!pauseDetected)}
                            checked={!pauseDetected}
                            className="my-2"
                        />
                        <Button
                            label={showVideo ? "Stop video" : "Start video"}
                            variant="solid"
                            icon={showVideo ? <FaVideoSlash /> : <FaVideo />}
                            onClick={handleShowVideo}
                            style={{
                                backgroundColor:
                                    showVideo ? "#ff2c2c" : "black",
                            }}
                        />
                    </div>

                    <WebcamFeed
                        showVideo={showVideo}
                        updateVideo={handleShowVideo}
                        handDetection={handleHandDetection}
                        updatePrediction={handleDetectedWord}
                        pauseDetected={pauseDetected}
                        socketUrl={import.meta.env.VITE_BACKEND_WS_URL}
                    />
                </div>
                <div className="flex-1 mb-4 w-full flex flex-col justify-between items-center bg-white/90 border p-2 sm:p-4 rounded-2xl">
                    <div className="w-full">
                        <p className="text-md sm:text-2xl text-center capitalize font-semibold py-4">
                            Translated text
                        </p>

                        <p className="text-sm sm:text-lg tracking-wider text-wrap mt-2 p-2 rounded-2xl bg-background/40 border h-30 md:h-100 overflow-y-auto">
                            {showDetectedText}
                        </p>
                    </div>
                    <div className="flex flex-col justify-center items-center m-2 gap-2">
                        <Button
                            label="auto Correct all"
                            variant={
                                showDetectedText.trim().length === 0 ?
                                    "disabled"
                                :   "solid"
                            }
                            icon={<TiTick />}
                            onClick={handleAutoCorrect}
                        />
                        <div className="flex gap-2">
                            <Button
                                label="backspace"
                                variant="outline"
                                icon={<HiBackspace />}
                                onClick={handleBackspace}
                            />

                            <Button
                                label="Clear"
                                variant="outline"
                                icon={<MdClearAll />}
                                onClick={clearPredictedWords}
                            />
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
