import { ArrowUpRight } from "lucide-react";

export function Panel({ title, icon: Icon, action, children, className = "" }) {
  return (
    <section className={`panel ${className}`}>
      <header className="panel-heading">
        <h2>{Icon && <Icon aria-hidden="true" />}<span>{title}</span></h2>
        {action && <div className="panel-action">{action}</div>}
      </header>
      {children}
    </section>
  );
}

export function PageHeading({ eyebrow, title, description }) {
  return (
    <div className="page-heading">
      <div className="eyebrow">{eyebrow}</div>
      <h1>{title}</h1>
      <p>{description}</p>
    </div>
  );
}

export function EmptyState({ label = "No verified records available for this view." }) {
  return <div className="empty-state">{label}</div>;
}

export function ViewAll({ onClick }) {
  return <button className="text-link" onClick={onClick}>View all <ArrowUpRight size={13} /></button>;
}
