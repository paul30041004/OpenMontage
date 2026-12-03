import { Composition } from "remotion";
import { Scene, calculateMetadata, SceneProps } from "./ReviewCurator";

export const Root: React.FC = () => (
  <Composition
    id="ReviewCurator"
    component={Scene}
    durationInFrames={60 * 30}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={{ fps: 30, totalSeconds: 60, products: [], colors: {}, disclosure: "", sourceNote: "", beats: [] } as SceneProps}
    calculateMetadata={calculateMetadata}
  />
);
