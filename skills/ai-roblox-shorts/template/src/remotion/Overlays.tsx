// The retention format's overlays, on a canvas between the 3D picture and the captions.
import React, { useLayoutEffect, useRef } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";

import { drawOverlays, type Overlay } from "../headless/overlays";
import { useCaptionFont } from "./Captions";

export const OverlayLayer: React.FC<{ overlays: Overlay[] }> = ({ overlays }) => {
  const frame = useCurrentFrame();
  const { height, width } = useVideoConfig();
  const ready = useCaptionFont();
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (!ctx || !ready) return;
    ctx.clearRect(0, 0, width, height);
    drawOverlays(ctx, overlays, frame, width, height);
  });
  return <canvas ref={ref} width={width} height={height} style={{ position: "absolute", left: 0, top: 0 }} />;
};
