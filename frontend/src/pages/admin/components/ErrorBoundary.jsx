import { Component } from 'react';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null, info: null };
  }

  static getDerivedStateFromError(error) {
    return { error, info: null };
  }

  componentDidCatch(error, info) {
    this.setState({ error, info });
    // Surface to console so the user can read the real cause.
    console.error('[AdminDashboard ErrorBoundary]', error, info);
  }

  reset = () => this.setState({ error: null, info: null });

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="rounded-2xl border border-destructive/40 bg-destructive/10 p-6 text-destructive dark:text-rose-100">
        <p className="text-[11px] uppercase tracking-[0.32em] text-destructive/80 dark:text-rose-200/80">Render error</p>
        <h2 className="mt-2 font-display text-xl text-foreground">{String(this.state.error?.message || this.state.error)}</h2>
        <pre className="mt-3 max-h-64 overflow-auto rounded-lg border border-border/60 bg-background/70 p-3 text-[11px] text-destructive dark:text-rose-100">
          {this.state.info?.componentStack || String(this.state.error?.stack || this.state.error)}
        </pre>
        <button
          type="button"
          onClick={this.reset}
          className="mt-4 rounded-lg border border-destructive/40 bg-destructive/[0.08] px-3 py-1.5 text-[11px] uppercase tracking-[0.22em] text-destructive hover:border-destructive/60 dark:text-rose-100"
        >
          Reset
        </button>
      </div>
    );
  }
}
