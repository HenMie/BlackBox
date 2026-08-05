import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { FilePreviewCard, FileUploader } from "@/components/file-uploader";
import { AvatarUploader } from "@/components/avatar-uploader";
import { server } from "../mocks/server";

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: { name?: string; size?: number }) => {
    if (values?.name) {
      return `${key}:${values.name}`;
    }
    return values?.size ? `${key}:${values.size}` : key;
  },
}));

function createDeferred<T = void>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((resolvePromise) => {
    resolve = resolvePromise;
  });
  return { promise, resolve };
}

const successfulUpload = {
  id: "asset-uploaded",
  filename: "uploaded.txt",
  mime_type: "text/plain",
  file_size: 5,
  checksum: "checksum-uploaded",
  width: null,
  height: null,
  created_at: "2026-07-04T00:00:00Z",
};

describe("FileUploader", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("rejects unsupported file types before starting the upload request", async () => {
    const uploadHandler = vi.fn();
    server.use(
      http.post("/api/v1/media/upload", () => {
        uploadHandler();
        return HttpResponse.json(successfulUpload, { status: 201 });
      }),
    );
    render(<FileUploader accept="image/*" />);
    const file = new File(["plain text"], "note.txt", { type: "text/plain" });

    fireEvent.drop(screen.getByRole("button", { name: "dropOrClick" }), {
      dataTransfer: { files: [file] },
    });

    const alert = await screen.findByRole("alert", { name: "uploadFailed" });
    expect(alert).toHaveAccessibleDescription("unsupportedType");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(uploadHandler).not.toHaveBeenCalled();
  });

  it("shows a file-size error instead of silently ignoring oversized files", async () => {
    const user = userEvent.setup();
    const { container } = render(<FileUploader maxSizeMB={1} />);
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File([new Uint8Array(1024 * 1024 + 1)], "large.bin");

    expect(screen.getByRole("button", { name: "dropOrClick" })).toHaveAttribute(
      "title",
      "dropOrClick",
    );

    await user.upload(input, file);

    const alert = screen.getByRole("alert", { name: "uploadFailed" });
    const detail = screen.getByText("tooLarge:1");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(input.files).toHaveLength(0);
  });

  it("shows the concrete upload failure from the backend", async () => {
    const user = userEvent.setup();
    server.use(
      http.post("/api/v1/media/upload", () =>
        HttpResponse.json(
          { detail: "media upload rejected" },
          { status: 413 },
        ),
      ),
    );
    const { container } = render(<FileUploader />);
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File(["hello"], "note.txt", { type: "text/plain" });

    await user.upload(input, file);

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "uploadFailed" })).toHaveTextContent(
        "media upload rejected",
      );
    });
    const alert = screen.getByRole("alert", { name: "uploadFailed" });
    const detail = screen.getByText("media upload rejected");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("removes an image preview when the upload fails", async () => {
    const user = userEvent.setup();
    const originalCreateObjectURL = URL.createObjectURL;
    const originalRevokeObjectURL = URL.revokeObjectURL;
    const createObjectURL = vi.fn().mockReturnValue("blob:failed-preview");
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: createObjectURL,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: revokeObjectURL,
    });

    server.use(
      http.post("/api/v1/media/upload", () =>
        HttpResponse.json(
          { detail: "image upload rejected" },
          { status: 422 },
        ),
      ),
    );

    try {
      const { container } = render(<FileUploader accept="image/*" />);
      const input = container.querySelector("input[type='file']") as HTMLInputElement;
      const file = new File(["image"], "portrait.png", { type: "image/png" });

      await user.upload(input, file);

      await waitFor(() => {
        expect(screen.getByRole("alert", { name: "uploadFailed" })).toHaveTextContent(
          "image upload rejected",
        );
      });
      expect(screen.queryByRole("img", { name: "previewAlt" })).not.toBeInTheDocument();
      expect(createObjectURL).toHaveBeenCalledWith(file);
      expect(revokeObjectURL).toHaveBeenCalledWith("blob:failed-preview");
    } finally {
      Object.defineProperty(URL, "createObjectURL", {
        configurable: true,
        value: originalCreateObjectURL,
      });
      Object.defineProperty(URL, "revokeObjectURL", {
        configurable: true,
        value: originalRevokeObjectURL,
      });
    }
  });

  it("announces file uploads while the request is pending", async () => {
    const user = userEvent.setup();
    const pendingUpload = createDeferred();
    server.use(
      http.post("/api/v1/media/upload", () =>
        pendingUpload.promise.then(() => HttpResponse.json(successfulUpload, { status: 201 })),
      ),
    );
    const { container } = render(<FileUploader />);
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File(["hello"], "note.txt", { type: "text/plain" });

    const uploadPromise = user.upload(input, file);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "uploadingFile" })).toHaveAttribute(
        "aria-busy",
        "true",
      );
      const status = screen.getByRole("status");
      expect(status).toHaveTextContent("uploadingFileStatus");
      expect(status).toHaveAttribute("aria-busy", "true");
      expect(status).toHaveAttribute("aria-live", "polite");
      expect(status).toHaveAttribute("aria-atomic", "true");
      expect(screen.getByRole("button", { name: "uploadingFile" }).querySelector(".animate-spin")).toHaveAttribute(
        "aria-hidden",
        "true",
      );
    });

    pendingUpload.resolve();
    await uploadPromise;

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "dropOrClick" })).toHaveAttribute(
        "aria-busy",
        "false",
      );
    });
  });

  it("exposes the file preview remove action by name", async () => {
    const user = userEvent.setup();
    const onRemove = vi.fn();

    render(
      <FilePreviewCard
        asset={{
          id: "asset-1",
          filename: "note.txt",
          mime_type: "text/plain",
          file_size: 42,
          checksum: "checksum",
          width: null,
          height: null,
          created_at: "2026-07-04T00:00:00Z",
        }}
        onRemove={onRemove}
      />,
    );

    expect(screen.getByText("note.txt")).toHaveAttribute("title", "note.txt");

    await user.click(screen.getByRole("button", { name: "removeFileFor:note.txt" }));

    expect(onRemove).toHaveBeenCalledTimes(1);
  });
});

describe("AvatarUploader", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("rejects non-image avatars before starting the upload request", async () => {
    const onAvatarChange = vi.fn();
    const uploadHandler = vi.fn();
    server.use(
      http.post("/api/v1/media/upload", () => {
        uploadHandler();
        return HttpResponse.json(successfulUpload, { status: 201 });
      }),
    );
    const { container } = render(
      <AvatarUploader currentAvatarUrl={null} name="A" onAvatarChange={onAvatarChange} />,
    );
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File(["plain text"], "note.txt", { type: "text/plain" });

    fireEvent.change(input, { target: { files: [file] } });

    const alert = await screen.findByRole("alert", { name: "avatarUploadFailed" });
    expect(alert).toHaveAccessibleDescription("avatarUnsupportedType");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(uploadHandler).not.toHaveBeenCalled();
    expect(onAvatarChange).not.toHaveBeenCalled();
  });

  it("shows a file-size error instead of silently ignoring oversized avatars", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <AvatarUploader currentAvatarUrl={null} name="A" onAvatarChange={vi.fn()} />,
    );
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File([new Uint8Array(5 * 1024 * 1024 + 1)], "large.png", {
      type: "image/png",
    });

    await user.upload(input, file);

    const alert = screen.getByRole("alert", { name: "avatarUploadFailed" });
    const detail = screen.getByText("tooLarge:5");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(input.files).toHaveLength(0);
    expect(screen.getByRole("button", { name: "avatarUpload" })).toHaveAttribute(
      "title",
      "avatarUpload",
    );
  });

  it("shows the concrete avatar upload failure from the backend", async () => {
    const user = userEvent.setup();
    server.use(
      http.post("/api/v1/media/upload", () =>
        HttpResponse.json(
          { detail: "avatar upload rejected" },
          { status: 413 },
        ),
      ),
    );
    const { container } = render(
      <AvatarUploader currentAvatarUrl={null} name="A" onAvatarChange={vi.fn()} />,
    );
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File(["avatar"], "avatar.png", { type: "image/png" });

    await user.upload(input, file);

    await waitFor(() => {
      expect(screen.getByRole("alert", { name: "avatarUploadFailed" })).toHaveTextContent(
        "avatar upload rejected",
      );
    });
    const alert = screen.getByRole("alert", { name: "avatarUploadFailed" });
    const detail = screen.getByText("avatar upload rejected");

    expect(alert).toHaveAttribute("aria-describedby", detail.id);
    expect(alert).toHaveAttribute("aria-live", "assertive");
  });

  it("announces avatar uploads while the request is pending", async () => {
    const user = userEvent.setup();
    const onAvatarChange = vi.fn();
    const pendingUpload = createDeferred();
    server.use(
      http.post("/api/v1/media/upload", () =>
        pendingUpload.promise.then(() => HttpResponse.json(successfulUpload, { status: 201 })),
      ),
    );
    const { container } = render(
      <AvatarUploader currentAvatarUrl={null} name="A" onAvatarChange={onAvatarChange} />,
    );
    const input = container.querySelector("input[type='file']") as HTMLInputElement;
    const file = new File(["avatar"], "avatar.png", { type: "image/png" });

    const uploadPromise = user.upload(input, file);

    await waitFor(() => {
      const button = screen.getByRole("button", { name: "uploadingAvatar" });
      const status = screen.getByRole("status");

      expect(button).toHaveAttribute(
        "aria-busy",
        "true",
      );
      expect(status).toHaveTextContent("uploadingAvatarStatus");
      expect(status).toHaveAttribute("aria-busy", "true");
      expect(status).toHaveAttribute("aria-live", "polite");
      expect(status).toHaveAttribute("aria-atomic", "true");
      expect(button).toHaveAttribute("aria-describedby", status.id);
      expect(button.querySelector(".animate-spin")).toHaveAttribute("aria-hidden", "true");
    });

    pendingUpload.resolve();
    await uploadPromise;

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "avatarUpload" })).toHaveAttribute(
        "aria-busy",
        "false",
      );
    });
    expect(onAvatarChange).toHaveBeenCalledWith("/api/v1/media/asset-uploaded");
  });
});
