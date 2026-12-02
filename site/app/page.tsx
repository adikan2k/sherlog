// The home page replays the first story, the truckers' strike (D-078, D-081).
import { ReplayPage } from "@/components/ReplayPage";
import { replays } from "@/lib/data";

export default function Home() {
  return <ReplayPage r={replays[0]} />;
}
