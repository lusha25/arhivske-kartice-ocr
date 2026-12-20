using System.Collections.ObjectModel;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Microsoft.Win32;

namespace ArhivskeKartice;

public partial class MainWindow : Window
{
    private static readonly string[] Pripone = { ".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff" };
    private static readonly JsonSerializerOptions JsonMoznosti = new()
    {
        PropertyNameCaseInsensitive = true,
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };

    private readonly string _koren;
    private readonly ObservableCollection<SlikaVSeznamu> _slike = new();
    private RezultatKartice? _rezultat;
    private bool _tece;
    private string _napovedLevo = "";
    private string _napovedDesno = "";

    public MainWindow()
    {
        InitializeComponent();
        _koren = Okolje.Koren;
        lstSlike.ItemsSource = _slike;
        NaloziModele();
        txtStanje.Text = $"Projekt: {_koren}";
    }

    // ---------- Python in modeli ----------

    private string PythonExe()
    {
        var venv = Path.Combine(_koren, ".venv", "Scripts", "python.exe");
        return File.Exists(venv) ? venv : "python";
    }

    private void NaloziModele()
    {
        var mapa = Path.Combine(_koren, "modeli");
        var modeli = new List<string>();
        if (Directory.Exists(mapa))
            modeli = Directory.GetDirectories(mapa)
                .Where(d => File.Exists(Path.Combine(d, "config.json")))
                .Select(d => Path.GetFileName(d))
                .OrderBy(n => n, StringComparer.OrdinalIgnoreCase)
                .ToList();

        cmbModel.ItemsSource = modeli;
        // privzeto: zadnji učeni model (trocr-arhiv-N z največjim N), sicer prednaučeni
        var najnovejsi = modeli
            .Where(n => n.StartsWith("trocr-arhiv-"))
            .OrderBy(n => int.TryParse(n.Split('-').Last(), out var st) ? st : 0)
            .LastOrDefault();
        cmbModel.SelectedItem = najnovejsi ?? modeli.FirstOrDefault();
        if (modeli.Count == 0)
            txtOpozorila.Text = $"V mapi {mapa} ni modelov. Zaženi python\\prenesi_model.py.";
    }

    // ---------- izbira mape / slike ----------

    private async void btnMapa_Click(object sender, RoutedEventArgs e)
    {
        var okno = new OpenFolderDialog { Title = "Izberi mapo s slikami kartic" };
        if (okno.ShowDialog() == true)
            await NaloziMapoAsync(okno.FolderName, null);
    }

    private async void btnSlika_Click(object sender, RoutedEventArgs e)
    {
        var okno = new OpenFileDialog
        {
            Title = "Izberi sliko kartice",
            Filter = "Slike|*.jpg;*.jpeg;*.png;*.bmp;*.tif;*.tiff|Vse datoteke|*.*"
        };
        if (okno.ShowDialog() == true)
            await NaloziMapoAsync(Path.GetDirectoryName(okno.FileName)!, okno.FileName);
    }

    private async Task NaloziMapoAsync(string mapa, string? izbrana)
    {
        txtMapa.Text = mapa;
        _slike.Clear();
        PocistiRezultat();

        var poti = Directory.EnumerateFiles(mapa)
            .Where(p => Pripone.Contains(Path.GetExtension(p).ToLowerInvariant()))
            .OrderBy(p => p, StringComparer.OrdinalIgnoreCase)
            .ToList();
        txtStevilo.Text = $"Slik v mapi: {poti.Count}";
        if (poti.Count == 0)
        {
            txtStanje.Text = "V tej mapi ni slik (jpg, png, bmp, tif).";
            return;
        }

        foreach (var p in poti)
            _slike.Add(new SlikaVSeznamu { Pot = p });

        // izbira sproži prikaz; miniature se naložijo v ozadju
        var izbor = izbrana == null ? null : _slike.FirstOrDefault(s => s.Pot == izbrana);
        if (izbor != null) lstSlike.SelectedItem = izbor;

        foreach (var s in _slike.ToList())
        {
            var pot = s.Pot;
            s.Miniatura = await Task.Run(() => NaloziSliko(pot, 180));
        }
    }

    private void lstSlike_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (lstSlike.SelectedItem is not SlikaVSeznamu s) return;
        PocistiRezultat();
        imgKartica.Source = NaloziSliko(s.Pot, 0);
        btnObdelaj.IsEnabled = !_tece;
        txtStanje.Text = $"Izbrana slika: {s.Ime}. Klikni »Obdelaj izbrano sliko«.";
    }

    // ---------- obdelava ----------

    private async void btnObdelaj_Click(object sender, RoutedEventArgs e)
    {
        if (lstSlike.SelectedItem is not SlikaVSeznamu s) return;
        if (!int.TryParse(txtVrstice.Text, out var stVrstic) || stVrstic < 1 || stVrstic > 20)
        {
            MessageBox.Show("Število vrstic mora biti med 1 in 20.");
            return;
        }

        var skripta = Path.Combine(_koren, "python", "obdelaj.py");
        if (!File.Exists(skripta))
        {
            MessageBox.Show($"Ne najdem {skripta}.\nProjekt mora imeti mapo python z obdelaj.py.");
            return;
        }

        PocistiRezultat();
        _tece = true;
        btnObdelaj.IsEnabled = false;
        progres.Visibility = Visibility.Visible;
        txtStanje.Text = "Obdelujem… (prvi zagon modela traja nekaj sekund)";

        var izseki = Path.Combine(_koren, "rezultati", "kartice");
        var args = new List<string> { skripta, s.Pot, "--izseki", izseki, "--vrstice", stVrstic.ToString() };
        if (cmbModel.SelectedItem is string model)
        {
            args.Add("--model");
            args.Add(Path.Combine(_koren, "modeli", model));
        }
        if (chkObrezi.IsChecked != true) args.Add("--brez-obrezi");

        try
        {
            var (koda, izhod, napaka) = await Task.Run(() => ZazeniPython(args));
            if (koda != 0 || string.IsNullOrWhiteSpace(izhod))
            {
                txtStanje.Text = "Obdelava ni uspela.";
                txtOpozorila.Text = ZadnjeVrstice(napaka, 12);
                return;
            }

            _rezultat = JsonSerializer.Deserialize<RezultatKartice>(izhod, JsonMoznosti);
            if (_rezultat == null) throw new InvalidDataException("Prazen JSON.");
            PrikaziRezultat(_rezultat);
            txtStanje.Text = $"Končano: {_rezultat.Kartica} (model {_rezultat.Model}).";
        }
        catch (Exception ex)
        {
            txtStanje.Text = "Napaka pri obdelavi.";
            txtOpozorila.Text = ex.Message;
        }
        finally
        {
            _tece = false;
            progres.Visibility = Visibility.Collapsed;
            btnObdelaj.IsEnabled = lstSlike.SelectedItem != null;
        }
    }

    private (int koda, string izhod, string napaka) ZazeniPython(List<string> args)
    {
        var psi = new ProcessStartInfo(PythonExe())
        {
            WorkingDirectory = _koren,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        psi.Environment["PYTHONIOENCODING"] = "utf-8";
        psi.Environment["PYTHONUTF8"] = "1";
        foreach (var a in args) psi.ArgumentList.Add(a);

        using var proces = Process.Start(psi) ?? throw new InvalidOperationException("Python se ni zagnal.");
        var napakaNit = proces.StandardError.ReadToEndAsync();   // ločeno, da se cevi ne zablokirata
        var izhod = proces.StandardOutput.ReadToEnd();
        proces.WaitForExit();
        return (proces.ExitCode, izhod, napakaNit.Result);
    }

    private void PrikaziRezultat(RezultatKartice r)
    {
        txtVrsta.Text = $"Vrsta zadeve: {r.VrstaZadeve}";
        imgGlava.Source = NaloziSliko(r.Glava.Slika, 0);
        txtGlavaLevo.Text = r.Glava.Levo;
        txtGlavaDesno.Text = r.Glava.Desno;

        foreach (var v in r.Vrstice)
        {
            v.Predogled = NaloziSliko(v.Slika, 0);
            v.Napoved = v.Besedilo;   // izvirni izpis modela (za izračun CER)
        }
        _napovedLevo = r.Glava.Levo;
        _napovedDesno = r.Glava.Desno;
        lstVrstice.ItemsSource = r.Vrstice;

        var opozorila = new List<string>(r.Napake);
        if (!string.IsNullOrEmpty(r.Glava.Napaka))
            opozorila.Add("Glava ni prebrana (preveri, ali je nameščen Tesseract s slovenščino).");
        txtOpozorila.Text = string.Join(Environment.NewLine, opozorila.Distinct());

        btnShrani.IsEnabled = true;
        btnCer.IsEnabled = true;
        btnOdpriMapo.IsEnabled = Directory.Exists(r.Izseki);
    }

    // ---------- shranjevanje in pomožne ----------

    private void btnShrani_Click(object sender, RoutedEventArgs e)
    {
        if (_rezultat == null) return;
        _rezultat.Glava.Levo = txtGlavaLevo.Text;
        _rezultat.Glava.Desno = txtGlavaDesno.Text;   // morebitni ročni popravki
        if (_rezultat.Ocena != null) IzracunajOceno();   // ocena naj ustreza zadnjim popravkom
        var pot = Path.Combine(_rezultat.Izseki, "rezultat_potrjen.json");
        File.WriteAllText(pot, JsonSerializer.Serialize(_rezultat, JsonMoznosti), new UTF8Encoding(false));
        txtStanje.Text = $"Shranjeno: {pot}";
    }

    private void btnOdpriMapo_Click(object sender, RoutedEventArgs e)
    {
        if (_rezultat != null && Directory.Exists(_rezultat.Izseki))
            Process.Start(new ProcessStartInfo("explorer.exe", $"\"{_rezultat.Izseki}\"") { UseShellExecute = true });
    }

    private void PocistiRezultat()
    {
        _rezultat = null;
        txtVrsta.Text = "";
        txtGlavaLevo.Text = "";
        txtGlavaDesno.Text = "";
        txtOpozorila.Text = "";
        imgGlava.Source = null;
        lstVrstice.ItemsSource = null;
        btnShrani.IsEnabled = false;
        btnCer.IsEnabled = false;
        btnOdpriMapo.IsEnabled = false;
        txtOcena.Text = "";
    }

    private void btnCer_Click(object sender, RoutedEventArgs e)
    {
        IzracunajOceno();
    }

    /// <summary>CER/WER: pravilno = besedilo v poljih (po tvojih popravkih), prepoznano = izvirni izpis modela.</summary>
    private void IzracunajOceno()
    {
        if (_rezultat == null) return;
        var rokopis = _rezultat.Vrstice.Where(v => !v.Prazna)
            .Select(v => (pravilno: v.Besedilo, prepoznano: v.Napoved)).ToList();
        var glava = new List<(string pravilno, string prepoznano)>
        {
            (txtGlavaLevo.Text, _napovedLevo),
            (txtGlavaDesno.Text, _napovedDesno)
        };
        var (cerR, werR) = Metrika.CerWer(rokopis);
        var (cerG, werG) = Metrika.CerWer(glava);
        _rezultat.Ocena = new OcenaKartice
        {
            VrsticRokopis = rokopis.Count,
            CerRokopis = Math.Round(cerR, 4),
            WerRokopis = Math.Round(werR, 4),
            CerGlava = Math.Round(cerG, 4),
            WerGlava = Math.Round(werG, 4)
        };
        txtOcena.Text =
            $"Ocena (pravilno = besedilo v poljih po tvojih popravkih):\n" +
            $"  Rokopis, TrOCR ({rokopis.Count} vrstic): CER {cerR:P1}, WER {werR:P1}\n" +
            $"  Glava, Tesseract: CER {cerG:P1}, WER {werG:P1}";
    }

    private static string ZadnjeVrstice(string besedilo, int n)
    {
        var vrstice = besedilo.Split('\n', StringSplitOptions.RemoveEmptyEntries).Select(v => v.TrimEnd());
        return string.Join(Environment.NewLine, vrstice.TakeLast(n));
    }

    /// <summary>Naloži sliko brez zaklepanja datoteke. širina=0 pomeni polno velikost.</summary>
    private static ImageSource? NaloziSliko(string pot, int sirina)
    {
        try
        {
            if (!File.Exists(pot)) return null;
            var bmp = new BitmapImage();
            bmp.BeginInit();
            bmp.CacheOption = BitmapCacheOption.OnLoad;
            bmp.CreateOptions = BitmapCreateOptions.IgnoreImageCache;
            if (sirina > 0) bmp.DecodePixelWidth = sirina;
            bmp.UriSource = new Uri(pot);
            bmp.EndInit();
            bmp.Freeze();   // omogoči nalaganje v ozadju
            return bmp;
        }
        catch
        {
            return null;
        }
    }
}
