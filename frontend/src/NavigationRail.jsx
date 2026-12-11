export default function NavigationRail({
  currentUser,
  onOpenChats,
  onOpenCommands,
  onOpenProfile,
  profileActive,
}) {
  return (
    <nav className="navigation-rail" aria-label="Main navigation">
      <button aria-label="REISHI home" className="rail-brand" onClick={onOpenChats} type="button">R</button>
      <button aria-label="Chats" className={`rail-action${profileActive ? '' : ' active'}`} onClick={onOpenChats} title="Chats" type="button">
        <span aria-hidden="true">▤</span>
      </button>
      <button aria-label="Open command palette" className="rail-action" onClick={onOpenCommands} title="Search and jump (Ctrl/⌘ K)" type="button">
        <span aria-hidden="true">⌕</span>
      </button>
      <span className="rail-spacer" />
      <button
        aria-label={`View profile for ${currentUser}`}
        aria-pressed={profileActive}
        className={`rail-user${profileActive ? ' active' : ''}`}
        onClick={onOpenProfile}
        title={`Profile: ${currentUser}`}
        type="button"
      >





        
        {(currentUser || '?').slice(0, 1).toUpperCase()}
      </button>
    </nav>
  );
}
   
   
   














