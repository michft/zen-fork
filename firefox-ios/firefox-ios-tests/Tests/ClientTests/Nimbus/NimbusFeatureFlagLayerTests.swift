// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at http://mozilla.org/MPL/2.0/

// TODO: Reimpelement once FxNimbus is open and able to be mocked properly
// import Foundation
// @testable import Client
// import MozillaAppServices
// import XCTest
//
// class NimbusFeatureFlagLayerTests: XCTestCase {
//
//    override func setUp() {
//        super.setUp()
//    }
//
//    override func tearDown() {
//        super.tearDown()
//    }
//
//    func testInitializationOfDefaultFeatures() {
//        let nimbusLayer = NimbusFeatureFlagLayer()
//
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.jumpBackIn))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.merino))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.recentlySaved))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.topSites))
//        XCTAssertFalse(nimbusLayer.checkNimbusConfigFor(.inactiveTabs))
//    }
//
//    func testInitializedWithTrueValues() {
//        let homescreenSettings = [HomeScreenSection.jumpBackIn: true,
//                                  HomeScreenSection.merino: true,
//                                  HomeScreenSection.libraryShortcuts: true,
//                                  HomeScreenSection.topSites: true,
//                                  HomeScreenSection.recentExplorations: true,
//                                  HomeScreenSection.recentlySaved: true]
//
//        let tabTraySettings = [TabTraySection.inactiveTabs: true]
//        let features = initializeFeaturesWith(homescreenSettings, and: tabTraySettings)
//
//        let nimbusLayer = NimbusFeatureFlagLayer(with: features)
//        nimbusLayer.updateData()
//
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.jumpBackIn))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.merino))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.recentlySaved))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.topSites))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.inactiveTabs))
//    }
//
//    func testUpdatingFeaturesOnRestart() {
//        var homescreenSettings = [HomeScreenSection.jumpBackIn: true,
//                                  HomeScreenSection.merino: true,
//                                  HomeScreenSection.libraryShortcuts: true,
//                                  HomeScreenSection.topSites: true,
//                                  HomeScreenSection.recentExplorations: true,
//                                  HomeScreenSection.recentlySaved: true]
//
//        var tabTraySettings = [TabTraySection.inactiveTabs: true]
//        let features = initializeFeaturesWith(homescreenSettings, and: tabTraySettings)
//
//        let nimbusLayer = NimbusFeatureFlagLayer(with: features)
//        nimbusLayer.updateData()
//
//        // New Nimbus configuration downloaded simulation
//        homescreenSettings[HomeScreenSection.merino] = false
//        homescreenSettings[HomeScreenSection.libraryShortcuts] = false
//        homescreenSettings[HomeScreenSection.recentExplorations] = false
//        tabTraySettings[TabTraySection.inactiveTabs] = false
//
//        features.homescreen = {
//            FeatureHolder({ FxNimbus.shared.api }, "homescreen") { (variables) in
//                let homescreen = Homescreen(variables)
//                homescreen.sectionsEnabled = homescreenSettings
//                return homescreen
//            }
//        }()
//
//        features.tabTrayFeature = {
//            FeatureHolder({ FxNimbus.shared.api }, "tabTrayFeature") { (variables) in
//                let tabTrayFeature = TabTrayFeature(variables)
//                tabTrayFeature.sectionsEnabled = tabTraySettings
//                return tabTrayFeature
//            }
//        }()
//
//        nimbusLayer.updateData()
//
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.jumpBackIn))
//        XCTAssertFalse(nimbusLayer.checkNimbusConfigFor(.merino))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.recentlySaved))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.topSites))
//        XCTAssertFalse(nimbusLayer.checkNimbusConfigFor(.inactiveTabs))
//    }
//
//    func testIncompleteData() {
//        let homescreenSettings = [HomeScreenSection.jumpBackIn: true,
//                                  HomeScreenSection.recentlySaved: true]
//
//        let features = Features()
//        features.homescreen = {
//            FeatureHolder({ FxNimbus.shared.api }, "homescreen") { (variables) in
//                let homescreen = Homescreen(variables)
//                homescreen.sectionsEnabled = homescreenSettings
//                return homescreen
//            }
//        }()
//
//        let nimbusLayer = NimbusFeatureFlagLayer(with: features)
//        nimbusLayer.updateData()
//
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.jumpBackIn))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.merino))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.recentlySaved))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.topSites))
//        XCTAssertTrue(nimbusLayer.checkNimbusConfigFor(.inactiveTabs))
//    }
//
//    private func initializeFeaturesWith(
//        _ homescreenSettings: [HomeScreenSection: Bool],
//        and tabTraySettings: [TabTraySection: Bool]
//    ) -> Features {
//
//        let features = Features()
//
//        features.homescreen = {
//            FeatureHolder({ FxNimbus.shared.api }, "homescreen") { (variables) in
//                let homescreen = Homescreen(variables)
//                homescreen.sectionsEnabled = homescreenSettings
//                return homescreen
//            }
//        }()
//
//        features.tabTrayFeature = {
//            FeatureHolder({ FxNimbus.shared.api }, "tabTrayFeature") { (variables) in
//                let tabTrayFeature = TabTrayFeature(variables)
//                tabTrayFeature.sectionsEnabled = tabTraySettings
//                return tabTrayFeature
//            }
//        }()
//
//        return features
//    }
// }

import Shared
import XCTest

@testable import Client

final class PersonalTeamNimbusFeatureFlagTests: XCTestCase {
    override func setUp() {
        super.setUp()
    }

    override func tearDown() {
        FxNimbus.shared.features.browserDataTransferFeature.with { variables in
            BrowserDataTransferFeature(variables)
        }
        FxNimbus.shared.features.vpnFeature.with { variables in
            VpnFeature(variables)
        }
        super.tearDown()
    }

    func testPersonalTeamBuild_disablesBrowserDataTransferAndVPNFeatures() {
        FxNimbus.shared.features.browserDataTransferFeature.with { _ in
            BrowserDataTransferFeature(exportEnabled: true, importEnabled: true)
        }
        FxNimbus.shared.features.vpnFeature.with { _ in
            VpnFeature(
                enabled: true,
                leakGuardToast: true,
                onboardingSheet: true,
                reconnectAtLaunch: true,
                statusPill: true
            )
        }

        let gatedFeatures: [FeatureFlagID] = [
            .browserDataExport,
            .browserDataImport,
            .vpnFeature,
            .vpnLeakGuardToast,
            .vpnOnboardingSheet,
            .vpnReconnectAtLaunch,
            .vpnStatusPill
        ]
        let prefs = MockProfilePrefs()
        let personalTeamLayer = NimbusFeatureFlagLayer(isPersonalTeamBuild: true)
        let standardLayer = NimbusFeatureFlagLayer(isPersonalTeamBuild: false)

        for feature in gatedFeatures {
            XCTAssertFalse(personalTeamLayer.checkNimbusConfigFor(feature, with: prefs))
            XCTAssertTrue(standardLayer.checkNimbusConfigFor(feature, with: prefs))
        }
    }

    func testPersonalTeamBuild_ignoresSavedDebugOverrides() throws {
        FxNimbus.shared.features.browserDataTransferFeature.with { _ in
            BrowserDataTransferFeature(exportEnabled: false, importEnabled: false)
        }
        FxNimbus.shared.features.vpnFeature.with { _ in
            VpnFeature(
                enabled: false,
                leakGuardToast: false,
                onboardingSheet: false,
                reconnectAtLaunch: false,
                statusPill: false
            )
        }

        let gatedFeatures: [FeatureFlagID] = [
            .browserDataExport,
            .browserDataImport,
            .vpnFeature,
            .vpnLeakGuardToast,
            .vpnOnboardingSheet,
            .vpnReconnectAtLaunch,
            .vpnStatusPill
        ]
        let prefs = MockProfilePrefs()
        for feature in gatedFeatures {
            let debugKey = try XCTUnwrap(feature.debugKey)
            prefs.setBool(true, forKey: debugKey)
        }

        let personalTeamLayer = NimbusFeatureFlagLayer(isPersonalTeamBuild: true)
        for feature in gatedFeatures {
            XCTAssertFalse(personalTeamLayer.checkNimbusConfigFor(feature, with: prefs))
        }

        #if MOZ_CHANNEL_beta || MOZ_CHANNEL_developer
        let standardLayer = NimbusFeatureFlagLayer(isPersonalTeamBuild: false)
        for feature in gatedFeatures {
            XCTAssertTrue(standardLayer.checkNimbusConfigFor(feature, with: prefs))
        }
        #endif
    }
}
