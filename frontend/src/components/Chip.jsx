export default function Chip({ label, tag = false, onClick }) {
  return (
    <span
      onClick={onClick}
      className={`text-[11.5px] px-2.5 py-1 rounded-full border ${
        tag
          ? 'bg-herbSoft border-transparent text-herb'
          : 'bg-surface2 border-border text-muted'
      } ${onClick ? 'cursor-pointer hover:border-accent hover:text-text' : ''}`}
    >
      {label}
    </span>
  )
}
