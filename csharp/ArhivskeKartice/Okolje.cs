using System.IO;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace ArhivskeKartice;

/// <summary>Poti projekta (mapa seminarska, v kateri sta python\ in modeli\) in nalaganje slik.</summary>
public static class Okolje
{
    // Če aplikacije ne zaženeš iz mape projekta, se uporabi ta pot.
    public const string PrivzetiKoren = @"C:\Users\lukad\Desktop\claude prog\seminarska";

    public static string Koren { get; } = NajdiKoren();
    public static string Ucenje => Path.Combine(Koren, "ucenje");
    public static string Izseki => Path.Combine(Koren, "rezultati", "kartice");

    /// <summary>Gre navzgor od mape programa, dokler ne najde python\obdelaj.py.</summary>
    private static string NajdiKoren()
    {
        var mapa = new DirectoryInfo(AppContext.BaseDirectory);
        while (mapa != null)
        {
            if (File.Exists(Path.Combine(mapa.FullName, "python", "obdelaj.py")))
                return mapa.FullName;
            mapa = mapa.Parent;
        }
        return PrivzetiKoren;
    }

    /// <summary>Naloži sliko brez zaklepanja datoteke. širina=0 pomeni polno velikost.</summary>
    public static ImageSource? NaloziSliko(string pot, int sirina = 0)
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
            bmp.Freeze();
            return bmp;
        }
        catch
        {
            return null;
        }
    }
}
