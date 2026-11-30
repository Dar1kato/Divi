export function PageLayout({ title, children }) {
    return (
        <main className="min-h-screen bg-slate-50 px-4 py-10 text-slate-800 sm:px-6">
            <section className="mx-auto w-full max-w-3xl space-y-6 rounded-lg border border-dashed border-slate-300 bg-white p-6 shadow-sm sm:p-8">
                <header className="border-b border-dashed border-slate-200 pb-4">
                    <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
                </header>
                <div className="space-y-6">{children}</div>
            </section>
        </main>
    )
}
