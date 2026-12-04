// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "QualificationProbe",
    platforms: [.iOS(.v17)],
    products: [.library(name: "QualificationProbe", targets: ["QualificationProbe"])],
    targets: [.target(name: "QualificationProbe")]
)
