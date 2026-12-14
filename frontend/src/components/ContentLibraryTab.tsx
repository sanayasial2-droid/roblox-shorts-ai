"use client";

import { ExternalLink, Film, FileText, Sparkles } from "lucide-react";
import { useState } from "react";
import { ContentLibraryData, resolveMediaUrl } from "@/lib/api";

interface Props {
  data: ContentLibraryData | null;
}

export function ContentLibraryTab({ data }: Props) {
  const [selectedVideoId, setSelectedVideoId] = useState<number | null>(null);
  const selectedVideo = data?.videos.find((v) => v.id === selectedVideoId) || null;

  return (
    <div className="space-y-6">
      {/* Rendered Shorts */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold">
            <Film className="h-4 w-4 text-indigo-500" />
            Finished Videos & Publishing Status ({data?.videos.length ?? 0})
          </h3>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data?.videos.length ? (
            data.videos.map((v) => {
              const thumb = resolveMediaUrl(v.thumbnail_url);
              return (
                <div
                  key={v.id}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/60 p-4 dark:border-slate-800 dark:bg-slate-950/50"
                >
                  <div>
                    <div className="mb-3 flex items-start gap-3">
                      {thumb ? (
                        <img
                          src={thumb}
                          alt={v.youtube_title}
                          className="h-24 w-14 rounded-lg border border-slate-200 object-cover dark:border-slate-800"
                        />
                      ) : (
                        <div className="flex h-24 w-14 items-center justify-center rounded-lg bg-slate-200 text-[10px] text-slate-500 dark:bg-slate-800">
                          9:16
                        </div>
                      )}
                      <div className="min-w-0 flex-1">
                        <div className="line-clamp-2 text-sm font-semibold">{v.youtube_title}</div>
                        <div className="mt-1 flex flex-wrap gap-1.5 text-[11px]">
                          <span className="rounded-md bg-slate-200 px-2 py-0.5 font-medium dark:bg-slate-800">
                            {v.resolution} • {v.duration_sec}s
                          </span>
                          <span
                            className={`rounded-md px-2 py-0.5 font-semibold ${
                              v.qc_status === "passed" || v.qc_status === "repaired"
                                ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                                : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                            }`}
                          >
                            QC: {v.qc_status}
                          </span>
                          <span className="rounded-md bg-indigo-100 px-2 py-0.5 font-semibold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
                            {v.publish_status}
                          </span>
                        </div>
                      </div>
                    </div>

                    {v.scheduled_local_label && (
                      <p className="text-[11px] text-slate-500 dark:text-slate-400">
                        US Slot: {v.scheduled_local_label}
                      </p>
                    )}
                    {v.last_error && (
                      <p className="mt-1 text-[11px] text-amber-600 dark:text-amber-400">{v.last_error}</p>
                    )}
                  </div>

                  <div className="mt-3 flex items-center justify-between border-t border-slate-200 pt-3 text-xs dark:border-slate-800">
                    <button
                      onClick={() => setSelectedVideoId(v.id)}
                      className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                    >
                      Inspect Script & Preview
                    </button>
                    {v.youtube_url && (
                      <a
                        href={v.youtube_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300"
                      >
                        YouTube <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              );
            })
          ) : (
            <p className="text-xs text-slate-500">No rendered Shorts yet. Trigger a production cycle from Overview.</p>
          )}
        </div>
      </section>

      {/* Preview & Script Modal */}
      {selectedVideo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-start justify-between gap-4">
              <h4 className="text-base font-bold">{selectedVideo.youtube_title}</h4>
              <button
                onClick={() => setSelectedVideoId(null)}
                className="rounded-lg px-2.5 py-1 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                Close
              </button>
            </div>
            {resolveMediaUrl(selectedVideo.video_url) && (
              <video
                controls
                className="mx-auto mt-4 max-h-96 rounded-xl border border-slate-200 dark:border-slate-800"
                src={resolveMediaUrl(selectedVideo.video_url) || undefined}
              />
            )}
            <div className="mt-4">
              <h5 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <FileText className="h-3.5 w-3.5" /> Spoken Script
              </h5>
              <p className="mt-1 rounded-xl bg-slate-100 p-3 text-xs leading-relaxed dark:bg-slate-950">
                {selectedVideo.script_text}
              </p>
            </div>
            <div className="mt-4">
              <h5 className="text-xs font-semibold uppercase tracking-wide text-slate-500">QC Inspection Report</h5>
              <pre className="mt-1 overflow-x-auto rounded-xl bg-slate-100 p-3 text-[11px] dark:bg-slate-950">
                {JSON.stringify(selectedVideo.qc_report, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}

      {/* Concepts Library */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <Sparkles className="h-4 w-4 text-amber-500" />
          Generated Concepts & Originality Scores ({data?.concepts.length ?? 0})
        </h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-4">Title</th>
                <th className="py-2 pr-4">Game</th>
                <th className="py-2 pr-4">Format</th>
                <th className="py-2 pr-4">Score</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {data?.concepts.map((c) => (
                <tr key={c.id} className="border-b border-slate-100 dark:border-slate-800/60">
                  <td className="py-2.5 pr-4 font-medium">{c.title}</td>
                  <td className="py-2.5 pr-4 text-slate-500">{c.roblox_game}</td>
                  <td className="py-2.5 pr-4">{c.format_archetype}</td>
                  <td className="py-2.5 pr-4 font-semibold">{c.total_score}</td>
                  <td className="py-2.5">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium dark:bg-slate-800">
                      {c.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
