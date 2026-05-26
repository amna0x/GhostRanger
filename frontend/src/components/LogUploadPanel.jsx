import { useState } from 'react';
import { api } from '../api/client.js';
import { Button } from './ui/button.tsx';

export function LogUploadPanel({ onProcessed, showReportDownload = false, activeDataset = null, simulation = null, mode = 'Demo Mode' }) {
    const [fileName, setFileName] = useState('');
    const [loading, setLoading] = useState(false);
    const [reportBusy, setReportBusy] = useState(false);
    const [pendingEvents, setPendingEvents] = useState(null);
    const [message, setMessage] = useState('Upload a JSON log file containing an array of events or an object with an events field.');

    // Display-only — surface which BUILT-IN dataset is powering the live
    // simulation without touching the file input. Never auto-upload, never
    // populate the input, never pretend the user picked a file.
    const datasetReplay = !!simulation?.dataset_replay;
    const datasetName = activeDataset?.id ? `${activeDataset.id}.json` : (activeDataset?.name || null);
    const simulationRunning = !!simulation?.running;
    const isLive = mode === 'Real-Time Analysis' || mode === 'Live Monitoring Mode';
    // Built-in dataset banner only renders when a sim is actively running and
    // the backend reports a dataset replay (Demo / Enterprise modes).
    const showActiveDatasetBanner = simulationRunning && !isLive && !!datasetName;

    const handleFileChange = async (event) => {
        const file = event.target.files?.[0];

        if (!file) {
            return;
        }

        setFileName(file.name);
        setLoading(true);
        setMessage('Reading log file...');

        try {
            const rawText = await file.text();
            const parsed = JSON.parse(rawText);
            const events = Array.isArray(parsed) ? parsed : parsed.events;

            if (!Array.isArray(events) || events.length === 0) {
                throw new Error('JSON must contain an array of events.');
            }

            // Selecting a file MUST NOT start the engine. Hold the parsed
            // events and wait for the analyst to press "Analyze" — auto-running
            // here looked like the demo started on its own.
            setPendingEvents(events);
            setMessage(`${events.length} events ready from ${file.name}. Press Analyze to evaluate.`);
        } catch (error) {
            setPendingEvents(null);
            setMessage(error.message || 'Unable to process file.');
        } finally {
            setLoading(false);
        }
    };

    const handleAnalyze = async () => {
        if (!pendingEvents || loading) return;
        const events = pendingEvents;
        setLoading(true);
        setMessage('Analyzing uploaded events...');
        try {
            // Register the dataset so backend rebuilds active_users from THIS
            // file (10 users in -> 10 users out). Without this step the roster
            // stays pinned to the default 7-user demo dataset.
            const baseName = (fileName || 'uploaded_logs').replace(/\.json$/i, '') || 'uploaded_logs';
            try {
                await api.uploadDataset({ name: baseName, description: `Uploaded ${fileName}`, events });
                const loaded = await api.loadActiveDataset({ limit: Math.min(events.length, 20000), reset_state: true });
                const processedCount = loaded?.loaded ?? events.length;
                setMessage(`Loaded ${processedCount} events from ${fileName}. Roster derived from uploaded users.`);
            } catch (uploadErr) {
                const response = await api.analyzeBatch(events);
                const processedCount = response?.results?.length ?? events.length;
                setMessage(`Processed ${processedCount} events from ${fileName} (without dataset registration: ${uploadErr.message || 'schema mismatch'}).`);
            }
            onProcessed?.();
        } catch (error) {
            setMessage(error.message || 'Unable to process file.');
        } finally {
            setLoading(false);
        }
    };

    const handleDownloadReport = async () => {
        setReportBusy(true);
        try {
            const blob = await api.getSessionReportDocx('azure');
            const stamp = new Date().toISOString().replace(/[:.]/g, '-');
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `ghostranger-report-${stamp}.docx`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            URL.revokeObjectURL(url);
        } catch (err) {
            console.error('report download failed', err);
            setMessage('Could not download report. Try after running an analysis.');
        } finally {
            setReportBusy(false);
        }
    };

    return (
        <section className="panel-tight" data-dashboard-card>
            <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
                <div className="max-w-2xl">
                    <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Log Intake</p>
                    <h2 className="mt-2 font-display text-3xl text-foreground">Upload logs for batch analysis</h2>
                    <p className="mt-3 text-sm leading-6 text-muted-foreground">Drag in a JSON export and the detector will score it in bulk, which keeps the upload flow tied to the dashboard instead of a separate dead-end page.</p>
                </div>

                <div className="flex flex-col gap-3 sm:flex-row">
                    <label className="secondary-button cursor-pointer justify-center" data-dashboard-hover>
                        <input type="file" accept="application/json,.json" className="hidden" onChange={handleFileChange} />
                        Choose log file
                    </label>
                    <Button disabled={loading || !pendingEvents} variant="default" data-dashboard-hover onClick={handleAnalyze}>
                        {loading ? 'Processing...' : 'Analyze'}
                    </Button>
                    {showReportDownload && (
                        <Button
                            disabled={reportBusy}
                            variant="default"
                            data-dashboard-hover
                            onClick={handleDownloadReport}
                        >
                            {reportBusy ? 'Building report...' : 'Download Report'}
                        </Button>
                    )}
                </div>
            </div>

            {/* Display-only — dataset banner appears whenever any simulation is
                running. Never touches the file input or pretends the user picked
                a file. */}
            {showActiveDatasetBanner && (
                <div className="mt-4 rounded-2xl border border-border/60 bg-background/40 p-4 text-sm text-muted-foreground">
                    <p className="text-[10px] uppercase tracking-[0.28em] text-muted-foreground">Using simulation dataset</p>
                    <p className="mt-1 font-medium text-foreground">{datasetName}</p>
                    {!fileName && (
                        <p className="mt-2 text-xs text-amber-200/85">
                            No custom log file uploaded. Currently using built-in simulation dataset. Tip — upload your own logs for custom analysis.
                        </p>
                    )}
                </div>
            )}

            <div className="mt-4 rounded-2xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
                {fileName ? (
                    <p className="font-medium text-foreground">{fileName}</p>
                ) : showActiveDatasetBanner ? (
                    <>
                        <p className="text-[10px] uppercase tracking-[0.28em] text-muted-foreground">Simulation source</p>
                        <p className="font-medium text-foreground">{datasetName}</p>
                    </>
                ) : (
                    <p className="font-medium text-foreground">No file selected yet</p>
                )}
                <p className="mt-1">{message}</p>
            </div>
        </section>
    );
}