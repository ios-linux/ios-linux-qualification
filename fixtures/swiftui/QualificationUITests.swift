import XCTest

final class QualificationUITests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
    }

    func testNativeAccessibilityAndInteraction() {
        let app = XCUIApplication()
        app.launch()

        let title = app.staticTexts["reference-title"]
        XCTAssertTrue(title.waitForExistence(timeout: 15))
        XCTAssertEqual(title.label, "SwiftUI reference")

        let count = app.staticTexts["reference-count"]
        XCTAssertEqual(count.label, "Count: 0")
        app.buttons["reference-increment"].tap()
        XCTAssertEqual(count.label, "Count: 1")

        let secureField = app.secureTextFields["reference-password"]
        XCTAssertTrue(secureField.exists)
        secureField.tap()
        let syntheticValue = "masked42"
        secureField.typeText(syntheticValue)
        let accessibleValue = secureField.value as? String
        XCTAssertFalse(accessibleValue == syntheticValue)
        XCTAssertFalse(accessibleValue?.contains(syntheticValue) ?? false)
    }

    func testInjectedFailure() throws {
        try XCTSkipUnless(
            ProcessInfo.processInfo.environment["QUALIFICATION_EXPECT_FAILURE"] == "1",
            "Run only when exercising the failure path"
        )
        XCTFail("QUALIFICATION_EXPECTED_FAILURE")
    }

    func testFailureScreenshotAttachment() throws {
        try XCTSkipUnless(
            ProcessInfo.processInfo.environment["QUALIFICATION_EXPECT_FAILURE"] == "1",
            "Run only when exercising the failure path"
        )
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.staticTexts["reference-title"].waitForExistence(timeout: 30))
        XCTAssertEqual(app.staticTexts["reference-count"].label, "Count: 0")
        let attachment = XCTAttachment(data: app.screenshot().pngRepresentation, uniformTypeIdentifier: "public.png")
        attachment.name = "Qualification-failure-screenshot"
        attachment.lifetime = .deleteOnSuccess
        add(attachment)
        XCTFail("QUALIFICATION_SCREENSHOT_EXPECTED_FAILURE")
    }
}
