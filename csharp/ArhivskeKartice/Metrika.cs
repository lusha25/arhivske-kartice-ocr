namespace ArhivskeKartice;

/// <summary>CER in WER (Levenshteinova razdalja), enako kot jiwer v Pythonu.</summary>
public static class Metrika
{
    public static int Razdalja<T>(IReadOnlyList<T> a, IReadOnlyList<T> b) where T : IEquatable<T>
    {
        var prej = Enumerable.Range(0, b.Count + 1).ToArray();
        for (var i = 1; i <= a.Count; i++)
        {
            var tren = new int[b.Count + 1];
            tren[0] = i;
            for (var j = 1; j <= b.Count; j++)
            {
                var cena = a[i - 1].Equals(b[j - 1]) ? 0 : 1;
                tren[j] = Math.Min(Math.Min(prej[j] + 1, tren[j - 1] + 1), prej[j - 1] + cena);
            }
            prej = tren;
        }
        return prej[b.Count];
    }

    /// <summary>Napake vseh parov se seštejejo in delijo s skupno dolžino pravilnih besedil.</summary>
    public static (double cer, double wer) CerWer(IEnumerable<(string pravilno, string prepoznano)> pari)
    {
        int napakeZnakov = 0, znakov = 0, napakeBesed = 0, besed = 0;
        foreach (var (p, q) in pari)
        {
            var pravilno = p.Trim();
            var prepoznano = q.Trim();
            napakeZnakov += Razdalja(pravilno.ToCharArray(), prepoznano.ToCharArray());
            znakov += pravilno.Length;

            var bp = pravilno.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            var bq = prepoznano.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            napakeBesed += Razdalja(bp, bq);
            besed += bp.Length;
        }
        return (znakov > 0 ? napakeZnakov / (double)znakov : 0,
                besed > 0 ? napakeBesed / (double)besed : 0);
    }
}
