import { PlayerRating } from '@/types';
import PlayerAvatarCard from './PlayerAvatarCard';

interface TeamBoardProps {
  teamName: string;
  players: PlayerRating[];
  align?: 'left' | 'right';
  onPlayerClick?: (player: PlayerRating) => void;
}

export default function TeamBoard({ teamName, players, align = 'left', onPlayerClick }: TeamBoardProps) {
  // Separate players by position
  const allForwards = players.filter(p => ['C', 'LW', 'RW', 'F'].includes(p.position));
  const allDefence = players.filter(p => p.position === 'D');
  const goalies = players.filter(p => p.position === 'G');

  // Sort forwards and defence alphabetically for consistent display
  // No artificial limits - show all players up to the max of 20 per team
  // (Filter already enforces maxPerTeam: 20, so we just show them all)
  const forwards = allForwards.sort((a, b) => a.name.localeCompare(b.name));
  const defence = allDefence.sort((a, b) => a.name.localeCompare(b.name));

  const textAlign = align === 'right' ? 'text-right' : 'text-left';

  return (
    <section className="rounded-3xl bg-neutral-200 shadow-sm px-8 py-6">
      <div className={`text-[10px] font-semibold uppercase tracking-[0.25em] mb-1 ${textAlign}`}>
        {teamName}
      </div>

      {/* Forwards */}
      <div className="mb-8">
        <div className="text-[9px] font-semibold uppercase tracking-[0.25em] text-center mb-4">
          Forwards
        </div>
        <div className="grid grid-cols-3 gap-x-8 gap-y-6 justify-items-center">
          {forwards.map((p) => (
            <PlayerAvatarCard 
              key={p.id} 
              name={p.name} 
              rating={p.rating}
              headshotUrl={p.headshotUrl}
              onClick={onPlayerClick ? () => onPlayerClick(p) : undefined}
            />
          ))}
        </div>
      </div>

      {/* Defence */}
      <div className="mb-8">
        <div className="text-[9px] font-semibold uppercase tracking-[0.25em] text-center mb-4">
          Defence
        </div>
        <div className="grid grid-cols-2 gap-x-8 gap-y-6 justify-items-center">
          {defence.map((p) => (
            <PlayerAvatarCard 
              key={p.id} 
              name={p.name} 
              rating={p.rating}
              headshotUrl={p.headshotUrl}
              onClick={onPlayerClick ? () => onPlayerClick(p) : undefined}
            />
          ))}
        </div>
      </div>

      {/* Goalies */}
      {goalies.length > 0 && (
        <div>
          <div className="text-[9px] font-semibold uppercase tracking-[0.25em] text-center mb-4">
            Goalies
          </div>
          <div className="grid grid-cols-2 gap-x-8 gap-y-6 justify-items-center">
            {goalies.map((p) => (
              <PlayerAvatarCard 
                key={p.id} 
                name={p.name} 
                rating={p.rating}
                headshotUrl={p.headshotUrl}
                onClick={onPlayerClick ? () => onPlayerClick(p) : undefined}
              />
            ))}
            {goalies.length < 2 && (
              <div className="h-20 w-20 opacity-0" />
            )}
          </div>
        </div>
      )}
    </section>
  );
}

