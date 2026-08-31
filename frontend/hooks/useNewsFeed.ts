'use client';
import { useState, useEffect } from 'react';
import { API_BASE } from '@/lib/api';

export function useNewsFeed(limit = 10) {
    const [news, setNews] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);

    const refreshNews = async () => {
        try {
            const res = await fetch(`${API_BASE}/news`);
            if (res.ok) {
                const data = await res.json();
                setNews(data.slice(0, limit));
            }
        } catch (err) {
            console.error("Failed to fetch news:", err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        refreshNews();
    }, []);

    return { news, loading, refreshNews };
}
