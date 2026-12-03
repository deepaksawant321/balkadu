"use client";

import { useLocale } from "next-intl";
import { useEffect, useState } from "react";

import { LIVE, problemMessage } from "@/lib/api/auth";
import { listCatalogue, listSubjects, subjectChoices, toCatalogueItem } from "@/lib/api/learner";
import { CATALOGUE, SUBJECTS, type CatalogueItem } from "@/lib/demo/data";

export interface Catalogue {
  items: CatalogueItem[];
  subjects: { key: string; label: string }[];
  loading: boolean;
  error: string | null;
}

const DEMO_SUBJECTS = SUBJECTS.map((s) => ({ key: s, label: s }));

/** Ready lessons and subjects. Demo data unless NEXT_PUBLIC_API_MODE=live; `subject` is a subject key. */
export function useCatalogue(subject: string | null): Catalogue {
  const locale = useLocale();
  const [subjects, setSubjects] = useState<Catalogue["subjects"]>([]);
  const [items, setItems] = useState<CatalogueItem[]>([]);
  // `loaded` records which subject the items belong to, so a change of subject reads as loading again.
  const [state, setState] = useState<{ loaded: string | null | undefined; error: string | null }>({ loaded: undefined, error: null });

  useEffect(() => {
    if (!LIVE) return;
    void listSubjects().then((r) => r.ok && setSubjects(subjectChoices(r.data, locale)));
  }, [locale]);

  useEffect(() => {
    if (!LIVE) return;
    let cancelled = false;
    void listCatalogue(subject).then((r) => {
      if (cancelled) return;
      if (r.ok) {
        setItems(r.data.map(toCatalogueItem));
        setState({ loaded: subject, error: null });
      } else setState({ loaded: subject, error: problemMessage(r.problem) });
    });
    return () => {
      cancelled = true;
    };
  }, [subject]);

  return LIVE ? { items, subjects, loading: state.loaded !== subject, error: state.error } : { items: CATALOGUE, subjects: DEMO_SUBJECTS, loading: false, error: null };
}
