// The finished video: 3D reel + captions + audio. Layer order as measured: render (with shake and motion blur) →
// captions on top → encode. The audio is one pre-mixed file (voice + music bed), which stops dead where the mix ends.
import React from "react";
import { AbsoluteFill, Audio, staticFile } from "remotion";
import { CanvasHost } from "./CanvasHost";
import { Captions, RetentionLayer, type Caption } from "./Captions";
import type { Overlay } from "../headless/retentionText";

export type FinalProps = { shots: Record<string, unknown>; captions: Caption[]; audio?: string; scale?: number; style?: string; handle?: string; accent?: string; overlays?: Overlay[] };

export const Final: React.FC<FinalProps> = ({ shots, captions, audio, scale, style, handle, accent, overlays }) => (
  <AbsoluteFill style={{ background: "#000" }}>
    <CanvasHost program="reel" props={shots} scale={scale} />
    {style === "retention" ? <RetentionLayer captions={captions} overlays={overlays} handle={handle} accent={accent} /> : <Captions captions={captions} />}
    {audio ? <Audio src={staticFile(audio)} /> : null}
  </AbsoluteFill>
);

/** a single caption over a plain frame or a still: used to check the caption style against the reference */
export const CaptionTest: React.FC<{ word: string; background?: string }> = ({ word, background }) => (
  <AbsoluteFill style={{ background: "#5a5560" }}>
    {background ? <img src={staticFile(background)} style={{ position: "absolute", width: "100%", height: "100%" }} /> : null}
    <Captions captions={[{ w: word, f: 0 }]} />
  </AbsoluteFill>
);
