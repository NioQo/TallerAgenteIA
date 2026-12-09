import { Composition } from "remotion";
import { TallerPulso } from "./TallerPulso";
import { FPS, TOTAL } from "./theme";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="TallerPulso"
    component={TallerPulso}
    durationInFrames={TOTAL}
    fps={FPS}
    width={1920}
    height={1080}
  />
);
