import { memo } from "react";
import { parrotSvg, type ParrotPose } from "../art/parrot";

/** Style-1 parrot as inline SVG. Animation is CSS only and stops under prefers-reduced-motion. */
export const Parrot = memo(function Parrot({
  pose = "idle",
  className = "",
  still = false,
}: {
  pose?: ParrotPose;
  className?: string;
  still?: boolean;
}) {
  return (
    <span
      className={`parrot parrot-${pose} ${still ? "parrot-still" : ""} ${className}`}
      aria-hidden
      dangerouslySetInnerHTML={{ __html: parrotSvg(pose) }}
    />
  );
});
