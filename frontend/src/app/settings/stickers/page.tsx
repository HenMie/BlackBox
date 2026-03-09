import { redirect } from "next/navigation";

export default function StickerSettingsRedirectPage() {
  redirect("/settings?panel=stickers");
}
