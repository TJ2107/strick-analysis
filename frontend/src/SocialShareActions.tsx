import {
  buildSocialShareUrl,
  type SocialPlatform,
} from './share-analysis'

interface SocialShareActionsProps {
  text: string
  url: string
  onPrepareUpload: (platform: 'tiktok' | 'youtube') => void
}

const platforms: { id: SocialPlatform; label: string }[] = [
  { id: 'x', label: 'X' },
  { id: 'facebook', label: 'Facebook' },
  { id: 'tiktok', label: 'TikTok' },
  { id: 'youtube', label: 'YouTube' },
]

export function SocialShareActions({
  text,
  url,
  onPrepareUpload,
}: SocialShareActionsProps) {
  return (
    <div className="social-share-options">
      <div className="social-share-links">
        {platforms.map(({ id, label }) => (
          <a
            className="social-share-link"
            href={buildSocialShareUrl(id, text, url)}
            key={id}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => {
              if (id === 'tiktok' || id === 'youtube') onPrepareUpload(id)
            }}
          >
            {label} ↗
          </a>
        ))}
      </div>
      <p className="social-share-note">
        X et Facebook ouvrent le partage du texte et du lien; utilisez Carte PNG pour joindre une image.
        Pour TikTok ou YouTube,
        la légende est copiée et la carte PNG téléchargée. TikTok peut proposer la publication
        photo dans son application; YouTube exige une vidéo, à créer à partir de la carte.
      </p>
    </div>
  )
}
