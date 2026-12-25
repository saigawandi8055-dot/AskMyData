"use client";

import { useRef, useState } from "react";
import { FileSpreadsheet, UploadCloud } from "lucide-react";

interface UploadDropzoneProps {
  onFilesSelected: (files: File[]) => void;
  disabled?: boolean;
}

export function UploadDropzone({ onFilesSelected, disabled = false }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    onFilesSelected(Array.from(fileList));
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (!disabled) handleFiles(e.dataTransfer.files);
      }}
      onClick={() => !disabled && inputRef.current?.click()}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if ((e.key === "Enter" || e.key === " ") && !disabled) inputRef.current?.click();
      }}
      className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition ${
        dragging
          ? "border-tealAccent bg-tealAccent/5"
          : "border-mutedBlue/40 bg-white hover:border-tealAccent hover:bg-offWhite"
      } ${disabled ? "opacity-60 pointer-events-none" : ""}`}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".csv,.xlsx,.pdf"
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
      />
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-softGrey text-navy">
        <UploadCloud className="h-6 w-6" />
      </div>
      <p className="mt-3 text-base font-semibold text-navy">
        Drop CSV, Excel (.xlsx), or text-based PDF files here
      </p>
      <p className="mt-1 text-sm text-mutedBlue">
        Supports multiple CSVs, multi-sheet workbooks, or PDF tables · Up to 10 MB
      </p>
      <div className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-softGrey px-3 py-1.5 text-xs font-medium text-slateBlue">
        <FileSpreadsheet className="h-3.5 w-3.5" />
        Choose files from computer
      </div>
    </div>
  );
}
