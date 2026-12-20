using System.Text.Json.Serialization;
using System.Windows.Media;

namespace ArhivskeKartice;

// Oblika JSON-a, ki ga izpiše python\obdelaj.py
public class RezultatKartice
{
    [JsonPropertyName("kartica")] public string Kartica { get; set; } = "";
    [JsonPropertyName("vrstaZadeve")] public string VrstaZadeve { get; set; } = "";
    [JsonPropertyName("izseki")] public string Izseki { get; set; } = "";
    [JsonPropertyName("model")] public string Model { get; set; } = "";
    [JsonPropertyName("glava")] public GlavaKartice Glava { get; set; } = new();
    [JsonPropertyName("vrstice")] public List<VrsticaKartice> Vrstice { get; set; } = new();
    [JsonPropertyName("napake")] public List<string> Napake { get; set; } = new();
    [JsonPropertyName("ocena")] public OcenaKartice? Ocena { get; set; }
}

public class GlavaKartice
{
    [JsonPropertyName("slika")] public string Slika { get; set; } = "";
    [JsonPropertyName("levo")] public string Levo { get; set; } = "";
    [JsonPropertyName("desno")] public string Desno { get; set; } = "";
    [JsonPropertyName("napaka")] public string Napaka { get; set; } = "";
}

public class VrsticaKartice
{
    [JsonPropertyName("stevilka")] public int Stevilka { get; set; }
    [JsonPropertyName("slika")] public string Slika { get; set; } = "";
    [JsonPropertyName("prazna")] public bool Prazna { get; set; }
    [JsonPropertyName("besedilo")] public string Besedilo { get; set; } = "";
    [JsonPropertyName("tesseract")] public string Tesseract { get; set; } = "";

    // Samo za prikaz v oknu (ni del JSON-a)
    [JsonIgnore] public ImageSource? Predogled { get; set; }
    [JsonIgnore] public string Napoved { get; set; } = "";   // izvirni izpis modela (za izračun CER)
    [JsonIgnore] public string TesseractOpis => string.IsNullOrWhiteSpace(Tesseract) ? "" : "Tesseract: " + Tesseract;
    [JsonIgnore] public string Naslov => Prazna ? $"Vrstica {Stevilka} (prazna)" : $"Vrstica {Stevilka}";
}

// Ena slika v seznamu mape (miniatura se naloži kasneje, zato INotifyPropertyChanged)
public class SlikaVSeznamu : System.ComponentModel.INotifyPropertyChanged
{
    private ImageSource? _miniatura;

    public string Pot { get; set; } = "";
    public string Ime => System.IO.Path.GetFileName(Pot);

    public ImageSource? Miniatura
    {
        get => _miniatura;
        set
        {
            _miniatura = value;
            PropertyChanged?.Invoke(this, new System.ComponentModel.PropertyChangedEventArgs(nameof(Miniatura)));
        }
    }

    public event System.ComponentModel.PropertyChangedEventHandler? PropertyChanged;
}

// Ocena kartice: izpis modela primerjan z besedilom, ki ga je uporabnik popravil
public class OcenaKartice
{
    [JsonPropertyName("vrsticRokopis")] public int VrsticRokopis { get; set; }
    [JsonPropertyName("cerRokopis")] public double CerRokopis { get; set; }
    [JsonPropertyName("werRokopis")] public double WerRokopis { get; set; }
    [JsonPropertyName("cerGlava")] public double CerGlava { get; set; }
    [JsonPropertyName("werGlava")] public double WerGlava { get; set; }
}
