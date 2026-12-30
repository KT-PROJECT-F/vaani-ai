import {
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import { PhotoPicker } from "./PhotoPicker";

describe("PhotoPicker", () => {
  const onSubmit = vi.fn();

  beforeEach(() => {
    onSubmit.mockClear();

    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: vi.fn(() => "blob:test-preview"),
    });

    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: vi.fn(),
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  const createImage = (
    name = "photo.png",
    type = "image/png",
    size = 1024,
  ) => {
    return new File(["x".repeat(size)], name, { type });
  };

  const selectFile = (file: File) => {
    const input = screen.getByLabelText("Upload a photo");
    fireEvent.change(input, { target: { files: [file] } });
  };

  it.each([
    ["JPEG", "photo.jpg", "image/jpeg"],
    ["PNG", "photo.png", "image/png"],
    ["WebP", "photo.webp", "image/webp"],
  ])("previews a valid %s image", (_format, name, type) => {
    render(<PhotoPicker onSubmit={onSubmit} />);

    selectFile(createImage(name, type));

    expect(
      screen.getByAltText("Selected photo preview"),
    ).toHaveAttribute("src", "blob:test-preview");

    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
  });

  it("rejects unsupported file types", () => {
    render(<PhotoPicker onSubmit={onSubmit} />);

    selectFile(createImage("document.gif", "image/gif"));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Please select a JPEG, PNG, or WebP image.",
    );
    expect(screen.queryByAltText("Selected photo preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("rejects files larger than 5 MB", () => {
    render(<PhotoPicker onSubmit={onSubmit} />);

    const largeFile = createImage(
      "large.png",
      "image/png",
      5 * 1024 * 1024 + 1,
    );

    selectFile(largeFile);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Image must be 5 MB or smaller.",
    );
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("allows a file that is exactly 5 MB", () => {
    render(<PhotoPicker onSubmit={onSubmit} />);

    selectFile(
      createImage("maximum.png", "image/png", 5 * 1024 * 1024),
    );

    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("submits the selected file and trimmed note", () => {
    render(<PhotoPicker onSubmit={onSubmit} />);

    const file = createImage();

    selectFile(file);

    fireEvent.change(screen.getByLabelText("Optional note"), {
      target: { value: "  Water is leaking  " },
    });

    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(onSubmit).toHaveBeenCalledWith(file, "Water is leaking");
  });

  it("removes the selected photo and revokes its preview URL", () => {
    render(<PhotoPicker onSubmit={onSubmit} />);

    selectFile(createImage());

    expect(
      screen.getByAltText("Selected photo preview"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Remove" }));

    expect(
      screen.queryByAltText("Selected photo preview"),
    ).not.toBeInTheDocument();

    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:test-preview");
  });

  it("revokes the preview URL when the component unmounts", () => {
    const { unmount } = render(<PhotoPicker onSubmit={onSubmit} />);

    selectFile(createImage());

    unmount();

    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:test-preview");
  });
  it("does not submit when disabled", () => {
    const onSubmit = vi.fn();
    render(<PhotoPicker onSubmit={onSubmit} disabled />);

    expect(screen.getByRole("button", { name: "Sending..." })).toBeDisabled();
    expect(onSubmit).not.toHaveBeenCalled();
  });
  });
