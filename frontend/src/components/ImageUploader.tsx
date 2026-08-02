import { ChangeEvent, DragEvent, useState } from "react";

interface ImageUploaderProps {
  onImageSelected: (file: File) => void;
  isLoading: boolean;
}

/**
 * Ermöglicht das Hochladen eines Bildes per Drag & Drop oder klassischer
 * Dateiauswahl und zeigt eine Vorschau des ausgewählten Bildes an.
 */
export function ImageUploader({ onImageSelected, isLoading }: ImageUploaderProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);

  function handleFile(file: File | undefined) {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      window.alert("Bitte nur Bilddateien (JPEG, PNG, WEBP) hochladen.");
      return;
    }
    setPreviewUrl(URL.createObjectURL(file));
    onImageSelected(file);
  }

  function handleInputChange(event: ChangeEvent<HTMLInputElement>) {
    handleFile(event.target.files?.[0]);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragOver(false);
    handleFile(event.dataTransfer.files?.[0]);
  }

  return (
    <div
      className={`uploader ${isDragOver ? "uploader--drag-over" : ""}`}
      onDragOver={(event) => {
        event.preventDefault();
        setIsDragOver(true);
      }}
      onDragLeave={() => setIsDragOver(false)}
      onDrop={handleDrop}
    >
      {previewUrl ? (
        <img src={previewUrl} alt="Vorschau des hochgeladenen Bildes" className="uploader__preview" />
      ) : (
        <p className="uploader__placeholder">Bild hierher ziehen oder klicken, um ein Foto auszuwählen</p>
      )}

      <input
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onChange={handleInputChange}
        disabled={isLoading}
        className="uploader__input"
        aria-label="Bild auswählen"
      />

      {isLoading && <p className="uploader__status">Analysiere Bild …</p>}
    </div>
  );
}
