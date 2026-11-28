#include "ns3/netanim-module.h"
#include "ns3/applications-module.h"

#include "ns3/core-module.h"
#include "ns3/mobility-module.h"
#include "ns3/network-module.h"
#include "ns3/wifi-module.h"
#include "ns3/internet-module.h"

#include <iostream>
#include <fstream>
#include <sstream>
#include <vector>
#include <map>
#include <cmath>
#include <stdexcept>
#include <iomanip>

using namespace ns3;

// Structure d'un capteur
struct Capteur
{
    int id;
    double x;
    double y;
    double data;
};

int main(int argc, char *argv[])
{
    // PARAMETRES UAV
    const double altitude = 20.0;
    const double vitesse = 10.0;
    const double beta = 0.01; // secondes par kbit

    const double BS_X = 0.0;
    const double BS_Y = 0.0;

    std::map<int, Capteur> capteurs;
    std::vector<int> route;

    std::string ligne;

    // 1. LECTURE DES CAPTEURS
    std::ifstream fichier(
        "scratch/uav-data/capteurs_reseau_1.csv"
    );

    if (!fichier.is_open())
    {
        std::cerr << "Erreur : fichier capteurs introuvable\n";
        return 1;
    }

    std::getline(fichier, ligne);

    while (std::getline(fichier, ligne))
    {
        if (ligne.empty()) continue;

        std::stringstream ss(ligne);
        std::string id, x, y, data;

        std::getline(ss, id, ',');
        std::getline(ss, x, ',');
        std::getline(ss, y, ',');
        std::getline(ss, data, ',');

        Capteur c;

        c.id = std::stoi(id);
        c.x = std::stod(x);
        c.y = std::stod(y);
        c.data = std::stod(data);

        capteurs[c.id] = c;
    }

    fichier.close();

// 2. CHOIX DE L'ALGORITHME
std::string algorithme = "graphsage";

if (argc > 1)
{
    algorithme = argv[1];
}

if (algorithme != "gcn" &&
    algorithme != "gat" &&
    algorithme != "graphsage")
{
    std::cerr << "Algorithme inconnu\n";
    return 1;
}

std::string cheminRoute =
    "scratch/uav-data/route_" + algorithme + ".csv";

std::ifstream fichierRoute(cheminRoute);

if (!fichierRoute.is_open())
{
    std::cerr << "Erreur : route introuvable : "
              << cheminRoute << "\n";
    return 1;
}

std::cout << "Algorithme : " << algorithme << "\n";

    std::getline(fichierRoute, ligne);

    while (std::getline(fichierRoute, ligne))
    {
        if (ligne.empty()) continue;

        std::stringstream ss(ligne);
        std::string ordre, id;

        std::getline(ss, ordre, ',');
        std::getline(ss, id, ',');

        route.push_back(std::stoi(id));
    }

    fichierRoute.close();

    // 3. CREATION DES NOEUDS NS-3
    NodeContainer capteursNodes;
    capteursNodes.Create(capteurs.size());

    NodeContainer uavNode;
    uavNode.Create(1);

// Station de base : repere visuel uniquement
NodeContainer bsNode;
bsNode.Create(1);

MobilityHelper mobilityBS;
mobilityBS.SetMobilityModel(
    "ns3::ConstantPositionMobilityModel"
);
mobilityBS.Install(bsNode);

bsNode.Get(0)->GetObject<ConstantPositionMobilityModel>()
    ->SetPosition(Vector(0.0, 0.0, 0.0));
    // 4. POSITION DES CAPTEURS
    MobilityHelper mobilityCapteurs;

    Ptr<ListPositionAllocator> positions =
        CreateObject<ListPositionAllocator>();

    for (const auto& element : capteurs)
    {
        const Capteur& c = element.second;

        positions->Add(
            Vector(c.x, c.y, 0.0)
        );
    }

    mobilityCapteurs.SetPositionAllocator(positions);

    mobilityCapteurs.SetMobilityModel(
        "ns3::ConstantPositionMobilityModel"
    );

    mobilityCapteurs.Install(capteursNodes);

    // 5. MOBILITE DU DRONE
    MobilityHelper mobilityUav;

    mobilityUav.SetMobilityModel(
        "ns3::WaypointMobilityModel"
    );

    mobilityUav.Install(uavNode);

    
    // RESEAU WI-FI : CAPTEURS ET UAV

    // Regrouper les 100 capteurs et le drone
    NodeContainer wifiNodes;
    wifiNodes.Add(capteursNodes);
    wifiNodes.Add(uavNode);

    // Canal radio Wi-Fi
    YansWifiChannelHelper channel =
        YansWifiChannelHelper::Default();

    YansWifiPhyHelper phy;
    phy.SetChannel(channel.Create());

    // Configuration Wi-Fi
    WifiHelper wifi;
    wifi.SetStandard(WIFI_STANDARD_80211g);

    // Mode ad hoc : communication sans point d'acces
    WifiMacHelper mac;
    mac.SetType("ns3::AdhocWifiMac");

    // Installer les interfaces Wi-Fi
    NetDeviceContainer devices =
        wifi.Install(phy, mac, wifiNodes);

    // Installer TCP/IP
    InternetStackHelper internet;
    internet.Install(wifiNodes);

    // Attribuer les adresses IP
    Ipv4AddressHelper ipv4;
    ipv4.SetBase("10.1.1.0", "255.255.255.0");

    Ipv4InterfaceContainer interfaces =
        ipv4.Assign(devices);

    std::cout << "Reseau Wi-Fi configure : "
              << wifiNodes.GetN()
              << " noeuds\n";
    
    // RECEPTEUR UDP SUR LE DRONE
    uint16_t port = 9000;

    PacketSinkHelper sink(
        "ns3::UdpSocketFactory",
        InetSocketAddress(
            Ipv4Address::GetAny(),
            port
        )
    );

    ApplicationContainer serveur =
        sink.Install(uavNode.Get(0));

    serveur.Start(Seconds(0.0));

    serveur.Stop(Seconds(1000.0));   

    std::cout << "Recepteur UDP installe sur UAV\n";
// Adresse IP du drone pour les transmissions UDP
Ipv4Address adresseUav = interfaces.GetAddress(100);

    Ptr<WaypointMobilityModel> uav =
        uavNode.Get(0)->GetObject<WaypointMobilityModel>();

    // Position initiale
    uav->AddWaypoint(
        Waypoint(
            Seconds(0.0),
            Vector(BS_X, BS_Y, altitude)
        )
    );

    double temps = 0.0;
    double distanceTotale = 0.0;
    double xPrecedent = BS_X;
    double yPrecedent = BS_Y;

    // 6. AJOUT DES POINTS DE PASSAGE
    for (int id : route)
    {
        auto it = capteurs.find(id);

        if (it == capteurs.end())
        {
            std::cerr << "Capteur inconnu : " << id << "\n";
            return 1;
        }

        const Capteur& c = it->second;

        double dx = c.x - xPrecedent;
        double dy = c.y - yPrecedent;

        double distance = std::sqrt(
            dx * dx + dy * dy
        );

        // Temps = distance / vitesse
        temps += distance / vitesse;
        distanceTotale += distance;

        uav->AddWaypoint(
            Waypoint(
                Seconds(temps),
                Vector(c.x, c.y, altitude)
            )
        );

                // Temps de collecte au capteur
        double tempsCollecte = beta * c.data;

// Transmission UDP du capteur visite
uint32_t taillePaquet = 125;

// Conversion des kbits en octets
uint32_t nombrePaquets =
static_cast<uint32_t>(std::round(c.data));
UdpClientHelper client(adresseUav, port);

client.SetAttribute("MaxPackets", UintegerValue(nombrePaquets));
client.SetAttribute("Interval", TimeValue(Seconds(0.01)));
client.SetAttribute("PacketSize", UintegerValue(taillePaquet));

ApplicationContainer emetteur =
    client.Install(capteursNodes.Get(id));

emetteur.Start(Seconds(temps + 0.01));
emetteur.Stop(Seconds(temps + tempsCollecte));

        temps += tempsCollecte;

        // Le drone reste sur place pendant la collecte
        uav->AddWaypoint(
            Waypoint(
                Seconds(temps),
                Vector(c.x, c.y, altitude)
            )
        );        

        xPrecedent = c.x;
        yPrecedent = c.y;
    }

    // 7. RETOUR A LA STATION DE BASE
    double dx = BS_X - xPrecedent;
    double dy = BS_Y - yPrecedent;

    double distanceRetour = std::sqrt(
        dx * dx + dy * dy
    );

    temps += distanceRetour / vitesse;
    distanceTotale += distanceRetour;

    uav->AddWaypoint(
        Waypoint(
            Seconds(temps),
            Vector(BS_X, BS_Y, altitude)
        )
    );

    // 8. RESULTATS
    std::cout << std::fixed << std::setprecision(2);

    std::cout << "\n===== MOBILITE UAV NS-3 =====\n";

    std::cout << "Capteurs charges : "
              << capteurs.size() << "\n";

    std::cout << "Capteurs visites : "
              << route.size() << "\n";

    std::cout << "Altitude UAV : "
              << altitude << " m\n";

    std::cout << "Vitesse UAV : "
              << vitesse << " m/s\n";

    std::cout << "Distance totale : "
              << distanceTotale << " m\n";

    std::cout << "Duree totale : "
              << temps << " s\n";

// Animation NetAnim
std::string fichierAnimation =
    "resultats_ns3/animation_" + algorithme + ".xml";

AnimationInterface anim(fichierAnimation);
// Couleurs des 100 capteurs : bleu
for (uint32_t i = 0; i < capteursNodes.GetN(); i++)
{
    anim.UpdateNodeColor(capteursNodes.Get(i), 0, 100, 255);
    anim.UpdateNodeSize(capteursNodes.Get(i), 8, 8);
}

// Couleur du drone UAV : rouge
anim.UpdateNodeColor(uavNode.Get(0), 255, 0, 0);
anim.UpdateNodeSize(uavNode.Get(0), 18, 18);
anim.UpdateNodeDescription(uavNode.Get(0), "UAV");

// Station de base : couleur verte
anim.UpdateNodeColor(bsNode.Get(0), 0, 200, 0);
anim.UpdateNodeSize(bsNode.Get(0), 22, 22);
anim.UpdateNodeDescription(bsNode.Get(0), "BS");
std::cout << "Animation NetAnim : "
          << fichierAnimation << "\n";

    // 9. EXECUTION DE LA SIMULATION
    Simulator::Stop(Seconds(temps));

    Simulator::Run();
        Ptr<PacketSink> recepteur =
        DynamicCast<PacketSink>(serveur.Get(0));

    std::cout << "Donnees recues par UAV : "
              << recepteur->GetTotalRx()
              << " octets\n";

    // Position finale du drone
    Vector positionFinale = uav->GetPosition();

    std::cout << "\nPosition finale UAV : ("
              << positionFinale.x << ", "
              << positionFinale.y << ", "
              << positionFinale.z << ")\n";

    Simulator::Destroy();

    return 0;
}
