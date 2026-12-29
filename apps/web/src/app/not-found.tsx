import Link from "next/link";
export default function NotFound() {
  return (
    <section className="page-content">
      <h1>Page not found</h1>
      <p>Return to your local investigation workspace.</p>
      <Link className="button primary" href="/">
        Open Discovery
      </Link>
    </section>
  );
}
