import packageJson from "../../../package.json";
import { SettingsWorkspace } from "@/components/settings/settings-workspace";

const APP_VERSION = process.env.NEXT_PUBLIC_APP_VERSION ?? packageJson.version ?? "dev";

export default function SettingsPage() {
  return <SettingsWorkspace appVersion={APP_VERSION} />;
}
