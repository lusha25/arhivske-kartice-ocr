using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media.Imaging;
using Microsoft.Win32;

namespace ArhivskeKartice;

/// <summary>
/// Označevanje učnih podatkov (navodila: »WPF aplikacija za izdelavo učne množice«).
/// Poišče vse podmape »binarizirano« ali »vrstice« pod začetno mapo, prikaže slike po imenih,
/// shrani prepis, skupino, status in opombe v ucenje\evidenca.csv (+ train/validation/test.csv).
/// </summary>
public partial class OznacevanjeTab : UserControl
{
    private const string NiDolo = "Ni določeno";
    private static readonly string[] Pripone = { ".jpg", ".jpeg", ".png", ".bmp" };

    private readonly ObservableCollection<VrsticaZaOznacevanje> _vrstice = new();
    private List<VrsticaZaOznacevanje> _vse = new();
    private List<ZapisEvidence> _zapisi = new();
    private string _zacetna = "";
    private bool _nalagam;

    public OznacevanjeTab()
    {
        InitializeComponent();
        lstVrstice.ItemsSource = _vrstice;
        cmbSkupina.SelectedIndex = 0;
        IsVisibleChanged += (s, e) =>
        {
            if (e.NewValue is true) OsveziStatistiko();
        };
    }

    // ---------- začetna mapa in seznam ----------

    private void btnMapa_Click(object sender, RoutedEventArgs e)
    {
        var okno = new OpenFolderDialog { Title = "Izberi začetno mapo z arhivskimi karticami" };
        okno.InitialDirectory = Directory.Exists(Okolje.Izseki) ? Okolje.Izseki : Okolje.Koren;
        if (okno.ShowDialog() == true) NaloziZacetno(okno.FolderName);
    }

    private void btnOsvezi_Click(object sender, RoutedEventArgs e)
    {
        if (_zacetna != "") NaloziZacetno(_zacetna);
    }

    private void cmbVir_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (!IsLoaded || _zacetna == "") return;
        NaloziZacetno(_zacetna);
    }

    private void chkNeoznacene_Click(object sender, RoutedEventArgs e)
    {
        if (_vse.Count > 0) PrikaziSeznam();
    }

    private void btnOdpriMapo_Click(object sender, RoutedEventArgs e)
    {
        Directory.CreateDirectory(Okolje.Ucenje);
        Process.Start(new ProcessStartInfo("explorer.exe", $"\"{Okolje.Ucenje}\"") { UseShellExecute = true });
    }

    private void NaloziZacetno(string mapa)
    {
        var vir = (cmbVir.SelectedItem as ComboBoxItem)?.Content as string ?? "binarizirano";
        List<string> poti;
        try
        {
            var mape = new List<string>();
            if (string.Equals(new DirectoryInfo(mapa).Name, vir, StringComparison.OrdinalIgnoreCase))
                mape.Add(mapa);
            mape.AddRange(Directory.EnumerateDirectories(mapa, vir, SearchOption.AllDirectories));

            poti = mape
                .SelectMany(d => Directory.EnumerateFiles(d))
                .Where(p => Pripone.Contains(Path.GetExtension(p).ToLowerInvariant()))
                .Where(p => Path.GetFileName(p).StartsWith("vrstica_", StringComparison.OrdinalIgnoreCase))
                .OrderBy(p => p, StringComparer.OrdinalIgnoreCase)
                .ToList();
        }
        catch (Exception ex)
        {
            MessageBox.Show("Mape ni mogoče prebrati:\n" + ex.Message);
            return;
        }

        if (poti.Count == 0)
        {
            MessageBox.Show($"V izbrani mapi ni podmap »{vir}« s slikami vrstic (vrstica_01.jpg …).");
            return;
        }

        _zacetna = mapa;
        txtMapa.Text = mapa;
        _zapisi = Evidenca.Nalozi();
        _vse = poti.Select(p => new VrsticaZaOznacevanje { Pot = p, Zapis = NajdiZapis(p) }).ToList();
        PrikaziSeznam();
        OsveziStatistiko();
    }

    private void PrikaziSeznam()
    {
        var prej = lstVrstice.SelectedItem as VrsticaZaOznacevanje;
        var samoNeoznacene = chkNeoznacene.IsChecked == true;

        _nalagam = true;
        _vrstice.Clear();
        foreach (var v in _vse)
            if (!samoNeoznacene || v.Zapis == null)
                _vrstice.Add(v);
        _nalagam = false;

        if (_vrstice.Count == 0)
        {
            imgVrstica.Source = null;
            txtKartica.Text = "Ni slik za prikaz.";
            return;
        }
        var cilj = prej != null && _vrstice.Contains(prej)
            ? prej
            : _vrstice.FirstOrDefault(v => v.Zapis == null) ?? _vrstice[0];
        lstVrstice.SelectedItem = cilj;
    }

    private ZapisEvidence? NajdiZapis(string pot)
    {
        return _zapisi.FirstOrDefault(z => string.Equals(z.IzvornaPot, pot, StringComparison.OrdinalIgnoreCase));
    }

    // ---------- izbira slike ----------

    private void lstVrstice_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_nalagam || lstVrstice.SelectedItem is not VrsticaZaOznacevanje v) return;

        imgVrstica.Source = Okolje.NaloziSliko(v.Pot);
        txtKartica.Text = $"Kartica: {v.Kartica}     Datoteka: {v.Ime}     Slika {_vrstice.IndexOf(v) + 1} od {_vrstice.Count}";
        txtNasvet.Text = "";
        var skupinaKartice = SkupinaKartice(v.Kartica);

        if (v.Zapis != null)
        {
            txtPrepis.Text = v.Zapis.Prepis;
            chkPreverjen.IsChecked = v.Zapis.Status == "preverjeno";
            txtOpombe.Text = v.Zapis.Opombe;
            NastaviSkupino(v.Zapis.Skupina);
        }
        else
        {
            txtPrepis.Text = "";
            chkPreverjen.IsChecked = false;
            txtOpombe.Text = "";
            // vse vrstice iste kartice morajo biti v isti skupini
            NastaviSkupino(skupinaKartice ?? "");
        }

        if (skupinaKartice != null)
            txtNasvet.Text = $"Kartica {v.Kartica} je že v skupini »{skupinaKartice}«. Vse njene vrstice morajo biti v isti skupini.";

        txtPrepis.Focus();
        txtPrepis.SelectAll();
    }

    /// <summary>Skupina (train/validation/test), v kateri so že druge vrstice te kartice, sicer null.</summary>
    private string? SkupinaKartice(string kartica)
    {
        return _zapisi
            .Where(z => z.Kartica == kartica && JeUcnaSkupina(z.Skupina))
            .Select(z => z.Skupina)
            .FirstOrDefault();
    }

    private static bool JeUcnaSkupina(string skupina) =>
        skupina == "train" || skupina == "validation" || skupina == "test";

    private void NastaviSkupino(string skupina)
    {
        var iskana = skupina == "" ? NiDolo : skupina;
        foreach (var o in cmbSkupina.Items)
        {
            if (o is ComboBoxItem c && (c.Content as string) == iskana)
            {
                cmbSkupina.SelectedItem = c;
                return;
            }
        }
        cmbSkupina.SelectedIndex = 0;
    }

    // ---------- shranjevanje ----------

    private void txtPrepis_KeyDown(object sender, KeyEventArgs e)
    {
        if (e.Key == Key.Enter)
        {
            e.Handled = true;
            btnShrani_Click(sender, e);
        }
    }

    private void btnNazaj_Click(object sender, RoutedEventArgs e)
    {
        var i = lstVrstice.SelectedIndex;
        if (i > 0) lstVrstice.SelectedIndex = i - 1;
    }

    private void btnShrani_Click(object sender, RoutedEventArgs e)
    {
        if (lstVrstice.SelectedItem is not VrsticaZaOznacevanje v) return;

        var izbira = (cmbSkupina.SelectedItem as ComboBoxItem)?.Content as string ?? NiDolo;
        var skupina = izbira == NiDolo ? "" : izbira;
        var prepis = txtPrepis.Text.Trim();
        var opombe = txtOpombe.Text.Trim();
        var preverjen = chkPreverjen.IsChecked == true;

        // če uporabnik še ni ničesar vnesel, ne ustvarimo zapisa (kot v navodilih)
        if (v.Zapis == null && prepis == "" && opombe == "" && skupina == "" && !preverjen)
        {
            PojdiNaprej();
            return;
        }

        var jeUcna = JeUcnaSkupina(skupina);
        if (jeUcna && prepis == "")
        {
            MessageBox.Show("Vpiši prepis ali izberi skupino »izključi« (npr. za prazno vrstico).");
            return;
        }
        if (jeUcna && (prepis.Contains(" /") || prepis.Contains("/ ")))
        {
            var odgovor = MessageBox.Show(
                $"Prepis »{prepis}« ima presledek ob poševnici. Ali je ta presledek res na sliki?\n\n" +
                "Da = shrani tako, Ne = popravi.",
                "Dosledno zapisovanje", MessageBoxButton.YesNo, MessageBoxImage.Question);
            if (odgovor == MessageBoxResult.No) return;
        }

        if (jeUcna)
        {
            // druge vrstice iste kartice (brez te) ne smejo biti v drugi skupini
            var drugaSkupina = _zapisi
                .Where(z => z.Kartica == v.Kartica && z != v.Zapis && JeUcnaSkupina(z.Skupina))
                .Select(z => z.Skupina)
                .FirstOrDefault();
            if (drugaSkupina != null && drugaSkupina != skupina)
            {
                var odgovor = MessageBox.Show(
                    $"Druge vrstice kartice {v.Kartica} so v skupini »{drugaSkupina}«, ti pa si izbral »{skupina}«.\n" +
                    "Tako bi se podatki testne in učne množice mešali. Vseeno shranim?",
                    "Ista kartica v več skupinah", MessageBoxButton.YesNo, MessageBoxImage.Warning);
                if (odgovor == MessageBoxResult.No) return;
            }
        }

        try
        {
            var zapis = v.Zapis;
            if (zapis == null)
            {
                // tudi izključene slike dobijo ID, da se evidenca ohrani
                zapis = new ZapisEvidence
                {
                    Id = (_zapisi.Count == 0 ? 0 : _zapisi.Max(z => z.Id)) + 1,
                    Kartica = v.Kartica,
                    IzvornaPot = v.Pot
                };
                _zapisi.Add(zapis);
            }

            zapis.Prepis = prepis;
            zapis.Skupina = skupina;
            zapis.Status = preverjen ? "preverjeno" : "nepreverjeno";
            zapis.Opombe = opombe;

            if (jeUcna)
            {
                if (zapis.Slika == "")
                    zapis.Slika = Path.Combine("slike", $"u{zapis.Id:D5}.jpg");
                var cilj = Path.Combine(Okolje.Ucenje, zapis.Slika);
                Directory.CreateDirectory(Path.GetDirectoryName(cilj)!);
                KopirajKotJpeg(v.Pot, cilj);
            }
            else
            {
                // izključena (ali neopredeljena) slika ne sme ostati v ucenje\slike
                if (zapis.Slika != "")
                {
                    var stara = Path.Combine(Okolje.Ucenje, zapis.Slika);
                    if (File.Exists(stara)) File.Delete(stara);
                }
                zapis.Slika = "";
                if (skupina == "izključi") zapis.Prepis = "";
            }

            Evidenca.Shrani(_zapisi);
            v.Zapis = zapis;
        }
        catch (IOException ex)
        {
            MessageBox.Show($"Datoteke evidence ni mogoče zapisati (je odprta v Excelu?).\n\n{ex.Message}");
            return;
        }
        catch (Exception ex)
        {
            MessageBox.Show($"Napaka pri shranjevanju:\n{ex.Message}");
            return;
        }

        OsveziStatistiko();
        PojdiNaprej();
    }

    private void PojdiNaprej()
    {
        var i = lstVrstice.SelectedIndex;
        if (i + 1 < _vrstice.Count) lstVrstice.SelectedIndex = i + 1;
        else txtNasvet.Text = "To je bila zadnja slika na seznamu.";
    }

    private static void KopirajKotJpeg(string vir, string cilj)
    {
        var pripona = Path.GetExtension(vir).ToLowerInvariant();
        if (pripona == ".jpg" || pripona == ".jpeg")
        {
            File.Copy(vir, cilj, true);
            return;
        }
        var bmp = new BitmapImage();
        bmp.BeginInit();
        bmp.CacheOption = BitmapCacheOption.OnLoad;
        bmp.UriSource = new Uri(vir);
        bmp.EndInit();
        var kodirnik = new JpegBitmapEncoder { QualityLevel = 95 };
        kodirnik.Frames.Add(BitmapFrame.Create(bmp));
        using var tok = File.Create(cilj);
        kodirnik.Save(tok);
    }

    // ---------- statistika ----------

    private void OsveziStatistiko()
    {
        var zapisi = Evidenca.Nalozi();
        string Vrstica(string sk)
        {
            var z = zapisi.Where(x => x.JeUporaben && x.Skupina == sk).ToList();
            return $"{sk}: {z.Count} vrstic, {z.Select(x => x.Kartica).Distinct().Count()} kartic";
        }
        var oznaceno = _vse.Count(x => x.Zapis != null);
        var seznam = _vse.Count > 0 ? $"Označenih: {oznaceno} od {_vse.Count} slik na seznamu\n\n" : "";
        txtStatistika.Text =
            seznam + "Evidenca (uporabni zapisi)\n" + Vrstica("train") + "\n" + Vrstica("validation") + "\n" + Vrstica("test") +
            "\n\nCilj: vsaj 150 vrstic, od tega 20 ali več testnih iz kartic, ki niso v učni množici.";
    }
}

/// <summary>Slika vrstice v seznamu; Oznaka pokaže, da je že označena.</summary>
public class VrsticaZaOznacevanje : INotifyPropertyChanged
{
    private ZapisEvidence? _zapis;

    public string Pot { get; set; } = "";
    public string Ime => Path.GetFileName(Pot);

    /// <summary>Ime kartice = ime nadrejene mape podmape (npr. 021.01 pri ...\021.01\binarizirano\vrstica_01.jpg).</summary>
    public string Kartica => Directory.GetParent(Path.GetDirectoryName(Pot) ?? "")?.Name ?? "";

    public string Naslov => Kartica + "  " + Ime;
    public string Oznaka => _zapis == null ? "" : "✓ " + (_zapis.Skupina == "" ? "?" : _zapis.Skupina);

    public ZapisEvidence? Zapis
    {
        get => _zapis;
        set
        {
            _zapis = value;
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nameof(Oznaka)));
        }
    }

    public event PropertyChangedEventHandler? PropertyChanged;
}
