using System.IO;
using System.Text;
using System.Text.Json.Serialization;

namespace ArhivskeKartice;

/// <summary>Ena vrstica v ucenje\evidenca.csv (isti stolpci kot jih bere Python).</summary>
public class ZapisEvidence
{
    public int Id { get; set; }
    public string Slika { get; set; } = "";
    public string Kartica { get; set; } = "";
    public string IzvornaPot { get; set; } = "";
    public string Prepis { get; set; } = "";
    public string Status { get; set; } = "nepreverjeno";
    public string Skupina { get; set; } = "";
    public string Opombe { get; set; } = "";

    public bool JeUporaben =>
        Slika != "" && Prepis != "" && (Skupina == "train" || Skupina == "validation" || Skupina == "test");
}

/// <summary>Branje in pisanje evidenca.csv (UTF-8 z BOM, ločilo ;, vrstice CRLF).</summary>
public static class Evidenca
{
    public static readonly string[] Stolpci =
        { "id", "slika", "kartica", "izvorna_pot", "prepis", "status", "skupina", "opombe" };

    public static string Datoteka => Path.Combine(Okolje.Ucenje, "evidenca.csv");

    public static List<ZapisEvidence> Nalozi()
    {
        var seznam = new List<ZapisEvidence>();
        if (!File.Exists(Datoteka)) return seznam;

        var besedilo = File.ReadAllText(Datoteka, Encoding.UTF8);
        var vrstice = Razcleni(besedilo);
        for (var i = 1; i < vrstice.Count; i++)   // 0 = glava
        {
            var p = vrstice[i];
            string Polje(int k) => k < p.Count ? p[k] : "";
            int.TryParse(Polje(0), out var id);
            seznam.Add(new ZapisEvidence
            {
                Id = id,
                Slika = Polje(1),
                Kartica = Polje(2),
                IzvornaPot = Polje(3),
                Prepis = Polje(4),
                Status = Polje(5),
                Skupina = Polje(6),
                Opombe = Polje(7)
            });
        }
        return seznam;
    }

    /// <summary>Zapiše evidenca.csv in še train.csv, validation.csv in test.csv (kot v navodilih, poglavje 4.4).</summary>
    public static void Shrani(List<ZapisEvidence> zapisi)
    {
        Directory.CreateDirectory(Okolje.Ucenje);
        var urejeni = zapisi.OrderBy(z => z.Id).ToList();
        ZapisiDatoteko(Datoteka, urejeni);
        foreach (var skupina in new[] { "train", "validation", "test" })
            ZapisiDatoteko(Path.Combine(Okolje.Ucenje, skupina + ".csv"), urejeni.Where(z => z.Skupina == skupina));
    }

    private static void ZapisiDatoteko(string pot, IEnumerable<ZapisEvidence> zapisi)
    {
        var sb = new StringBuilder();
        sb.Append(string.Join(";", Stolpci)).Append("\r\n");
        foreach (var z in zapisi)
        {
            sb.Append(string.Join(";", new[]
            {
                z.Id.ToString(), Citiraj(z.Slika), Citiraj(z.Kartica), Citiraj(z.IzvornaPot),
                Citiraj(z.Prepis), Citiraj(z.Status), Citiraj(z.Skupina), Citiraj(z.Opombe)
            })).Append("\r\n");
        }
        File.WriteAllText(pot, sb.ToString(), new UTF8Encoding(true));
    }

    private static string Citiraj(string polje)
    {
        if (polje.IndexOfAny(new[] { ';', '"', '\n', '\r' }) < 0) return polje;
        return "\"" + polje.Replace("\"", "\"\"") + "\"";
    }

    private static List<List<string>> Razcleni(string t)
    {
        var vrstice = new List<List<string>>();
        var polja = new List<string>();
        var sb = new StringBuilder();
        var vNavodilih = false;

        void ZakljuciVrstico()
        {
            polja.Add(sb.ToString());
            sb.Clear();
            if (!(polja.Count == 1 && polja[0] == "")) vrstice.Add(polja);
            polja = new List<string>();
        }

        for (var i = 0; i < t.Length; i++)
        {
            var c = t[i];
            if (vNavodilih)
            {
                if (c == '"')
                {
                    if (i + 1 < t.Length && t[i + 1] == '"') { sb.Append('"'); i++; }
                    else vNavodilih = false;
                }
                else sb.Append(c);
            }
            else if (c == '"') vNavodilih = true;
            else if (c == ';') { polja.Add(sb.ToString()); sb.Clear(); }
            else if (c == '\r') { }
            else if (c == '\n') ZakljuciVrstico();
            else sb.Append(c);
        }
        if (sb.Length > 0 || polja.Count > 0) ZakljuciVrstico();
        return vrstice;
    }
}
