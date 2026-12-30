import { useMemo, useState } from 'react'

const FAQ_ITEMS = [
  {
    category: 'Pronostics et probabilités',
    question: 'Pourquoi une analyse à 50 % affiche-t-elle « NO BET » ?',
    answer:
      'Le pourcentage d’un marché et l’indice de confiance sur 10 sont deux choses différentes. Pour le modèle ESPN, le pronostic retient le meilleur des marchés + de 2,5 buts, - de 3 buts et les deux équipes marquent, seulement si sa probabilité atteint au moins 60 %. À 50 %, aucun marché ne franchit ce seuil : « NO BET » signifie que le modèle préfère ne pas recommander de pari.',
  },
  {
    category: 'Pronostics et probabilités',
    question: 'Pourquoi un match avec beaucoup de buts attendus n’a-t-il pas de pronostic valable ?',
    answer:
      'Les buts attendus sont une estimation moyenne pour chaque équipe, pas la probabilité qu’un marché soit gagnant. Même si cette estimation paraît élevée, le modèle peut évaluer à moins de 60 % les marchés proposés. Dans ce cas, il affiche « NO BET » plutôt qu’une recommandation trop incertaine.',
  },
  {
    category: 'Pronostics et probabilités',
    question: 'Que signifient « Plus de 2,5 », « Moins de 2,5 » et « Les 2 marquent » ?',
    answer:
      'Ces probabilités portent sur le match entier : plus de 2,5 signifie au moins 3 buts au total, moins de 2,5 signifie 0, 1 ou 2 buts, et « Les 2 marquent » signifie que chaque équipe marque au moins une fois. Le pronostic peut être libellé « - de 3 buts » : un total exact de 3 buts peut alors être remboursé selon les règles du pari.',
  },
  {
    category: 'Pronostics et probabilités',
    question: 'L’indice de confiance 5/10 signifie-t-il une chance de réussite de 50 % ?',
    answer:
      'Non. L’indice sur 10 résume la netteté des probabilités 1/N/2 et la couverture des données disponibles. Ce n’est pas le pourcentage d’un pronostic. Pour une chance estimée sur un marché, consultez son indicateur en pourcentage.',
  },
  {
    category: 'Pronostics et probabilités',
    question: 'Les buts attendus sont-ils le score exact prédit ?',
    answer:
      'Non. « 1,40 – 0,90 », par exemple, représente les moyennes de buts estimées pour le domicile et l’extérieur. Plusieurs scores restent possibles ; cette estimation n’annonce pas un score exact.',
  },
  {
    category: 'Données et historique',
    question: 'Les probabilités 1/N/2 doivent-elles totaliser 100 % ?',
    answer:
      'Elles représentent les issues domicile, match nul et extérieur et sont normalisées ensemble. Leur somme est donc proche de 100 % ; un petit écart peut venir de l’arrondi affiché.',
  },
  {
    category: 'Données et historique',
    question: 'Pourquoi un match ou une équipe est-il absent de l’analyse ?',
    answer:
      'Le calendrier et les statistiques dépendent des données ESPN disponibles pour chaque compétition. Vérifiez aussi la date, la compétition, la confédération et la recherche active, puis utilisez « Actualiser ». L’indicateur de couverture ESPN signale si certaines compétitions n’ont pas pu être chargées.',
  },
  {
    category: 'Données et historique',
    question: 'Pourquoi le score final n’apparaît-il pas encore dans l’historique ?',
    answer:
      'Les résultats finaux sont synchronisés depuis ESPN et peuvent ne pas être disponibles immédiatement. Utilisez « Synchroniser les scores » dans l’historique pour relancer la vérification. Les matchs à venir, reportés ou annulés ne sont pas comptés comme pronostics évalués.',
  },
  {
    category: 'Données et historique',
    question: 'Les statistiques des joueurs modifient-elles les pronostics actuels ?',
    answer:
      'Non. Les statistiques joueurs consultées dans les fiches et leur validation expérimentale sont séparées du modèle de pronostic actuellement utilisé.',
  },
  {
    category: 'Utilisation de l’application',
    question: 'Comment retrouver rapidement un match ?',
    answer:
      'Utilisez les filtres de date, compétition et confédération ainsi que la recherche dans la liste des rencontres. La navigation latérale permet aussi d’accéder au calendrier, à l’historique, aux Stacks et à cette FAQ.',
  },
  {
    category: 'Utilisation de l’application',
    question: 'À quoi sert la carte « Entraînement quotidien » ?',
    answer:
      'Elle indique la date et le résultat du dernier entraînement ainsi que des métriques de validation. Le bouton « Détails » permet d’ouvrir ou de replier le rapport. Ces métriques décrivent des performances passées et ne garantissent pas le résultat d’un match.',
  },
  {
    category: 'Utilisation de l’application',
    question: 'Les analyses garantissent-elles un résultat ?',
    answer:
      'Non. Ce sont des estimations statistiques fondées sur les données disponibles. Un événement sportif reste incertain, et une probabilité élevée n’est jamais une certitude ni une garantie de gain.',
  },
] as const

const FAQ_CATEGORIES = [
  'Pronostics et probabilités',
  'Données et historique',
  'Utilisation de l’application',
] as const

function normalizeSearchText(value: string) {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLocaleLowerCase('fr')
}

export function FAQSection() {
  const [query, setQuery] = useState('')
  const normalizedQuery = normalizeSearchText(query.trim())
  const filteredItems = useMemo(
    () => FAQ_ITEMS.filter((item) =>
      normalizeSearchText(`${item.question} ${item.answer} ${item.category}`)
        .includes(normalizedQuery),
    ),
    [normalizedQuery],
  )

  return (
    <section className="matches-section faq-section" id="faq">
      <div className="section-heading">
        <div>
          <div className="eyebrow section-eyebrow"><span /> CENTRE D’AIDE</div>
          <h2>Questions fréquentes</h2>
          <p className="section-subtitle">
            Comprendre les pronostics, les indicateurs et les fonctionnalités de l’application.
          </p>
        </div>
      </div>

      <label className="search-field faq-search">
        <span className="search-icon" aria-hidden="true">⌕</span>
        <input
          type="search"
          aria-label="Rechercher dans les questions fréquentes"
          placeholder="Rechercher une question ou un indicateur"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>

      <div className="faq-categories" aria-live="polite">
        {FAQ_CATEGORIES.map((category) => {
          const items = filteredItems.filter((item) => item.category === category)
          if (!items.length) return null

          return (
            <section className="faq-category" key={category} aria-label={category}>
              <h3>{category}</h3>
              <div className="faq-list">
                {items.map((item) => (
                  <details className="faq-item" key={item.question}>
                    <summary>{item.question}</summary>
                    <p>{item.answer}</p>
                  </details>
                ))}
              </div>
            </section>
          )
        })}
        {!filteredItems.length && (
          <p className="faq-empty" role="status">
            Aucune réponse trouvée. Essayez d’autres mots-clés.
          </p>
        )}
      </div>
    </section>
  )
}
